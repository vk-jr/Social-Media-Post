from flask import Flask, render_template, request, jsonify, redirect, url_for, flash, send_from_directory
from datetime import date, datetime, timedelta
import json

import os
import config
from core import models

app = Flask(__name__)
app.secret_key = config.SECRET_KEY
app.jinja_env.filters["fromjson"] = json.loads

# Initialize database and documents directory on startup
with app.app_context():
    models.init_db()
    os.makedirs(config.DOCUMENTS_DIR, exist_ok=True)


# ── Dashboard ──

@app.route("/")
def dashboard():
    todays_posts = models.get_todays_posts()
    morning = [p for p in todays_posts if p["slot"] == "morning"]
    evening = [p for p in todays_posts if p["slot"] == "evening"]
    trending = models.get_trending_topics(limit=5)
    streak = models.get_posting_streak()
    weekly_count = models.get_weekly_post_count()
    avg_engagement = models.get_avg_engagement()
    best_post = models.get_best_post()

    return render_template("dashboard.html",
                           morning_posts=morning,
                           evening_posts=evening,
                           trending=trending,
                           streak=streak,
                           weekly_count=weekly_count,
                           avg_engagement=avg_engagement,
                           best_post=best_post,
                           today=date.today().strftime("%A, %B %d, %Y"))


# ── Generate Posts ──

@app.route("/generate", methods=["GET"])
def generate_page():
    trending = models.get_trending_topics(limit=10)
    return render_template("generate.html",
                           templates=config.TEMPLATES,
                           pillars=config.PILLARS,
                           hook_types=config.HOOK_TYPES,
                           trending=trending)


@app.route("/api/generate", methods=["POST"])
def api_generate():
    data = request.json
    topic = data.get("topic", "")
    template = data.get("template", "Surprise me")
    pillar = data.get("pillar", "")
    spice_level = int(data.get("spice_level", 3))
    mood = data.get("mood", "")

    from core.generator import generate_posts
    try:
        result = generate_posts(topic=topic, template=template, pillar=pillar,
                                spice_level=spice_level, mood=mood)

        # Save both posts to DB
        for post_data in result.get("posts", []):
            post_id = models.create_post(
                slot=post_data["slot"],
                content=post_data["content"],
                template_used=post_data.get("template_used", template),
                hook_type=post_data.get("hook_type", ""),
                topic_pillar=pillar,
                topic=topic,
                spice_level=spice_level,
                hashtags=post_data.get("hashtags", []),
                scheduled_date=date.today().isoformat()
            )
            post_data["id"] = post_id

        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ── Post Actions ──

@app.route("/api/post/<int:post_id>/status", methods=["POST"])
def update_status(post_id):
    data = request.json
    status = data.get("status", "posted")
    models.update_post_status(post_id, status)
    return jsonify({"success": True})


@app.route("/api/post/<int:post_id>/content", methods=["POST"])
def update_content(post_id):
    data = request.json
    content = data.get("content", "")
    models.update_post_content(post_id, content)
    return jsonify({"success": True})


@app.route("/api/post/<int:post_id>", methods=["DELETE"])
def delete_post(post_id):
    models.delete_post(post_id)
    return jsonify({"success": True})


# ── Trending ──

@app.route("/trending")
def trending_page():
    topics = models.get_trending_topics(limit=30)
    return render_template("trending.html", topics=topics, pillars=config.PILLARS)


@app.route("/api/trending/refresh", methods=["POST"])
def refresh_trending():
    from core.scraper import scrape_all
    try:
        topics = scrape_all()
        models.save_trending_topics(topics)
        return jsonify({"success": True, "count": len(topics)})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ── Feedback ──

@app.route("/feedback")
def feedback_page():
    posted = models.get_posts_by_status("posted", limit=20)
    recent_feedback = models.get_all_feedback(limit=10)
    return render_template("feedback.html", posted_posts=posted, recent_feedback=recent_feedback)


@app.route("/api/feedback", methods=["POST"])
def submit_feedback():
    data = request.json
    models.create_feedback(
        post_id=int(data["post_id"]),
        likes=int(data.get("likes", 0)),
        comments=int(data.get("comments", 0)),
        shares=int(data.get("shares", 0)),
        impressions=int(data.get("impressions", 0)),
        rating=int(data.get("rating", 3)),
        what_worked=data.get("what_worked", ""),
        what_didnt=data.get("what_didnt", "")
    )

    # Trigger analyzer to update insights
    from core.analyzer import update_all_insights
    update_all_insights()

    return jsonify({"success": True})


# ── Analytics ──

@app.route("/analytics")
def analytics_page():
    days = request.args.get("days", 30, type=int)
    engagement_data = models.get_engagement_over_time(days)
    template_perf = models.get_template_performance()
    pillar_perf = models.get_pillar_performance()
    hook_perf = models.get_hook_performance()
    time_perf = models.get_time_performance()
    insights = models.get_insights()

    return render_template("analytics.html",
                           engagement_data=json.dumps(engagement_data),
                           template_perf=json.dumps(template_perf),
                           pillar_perf=json.dumps(pillar_perf),
                           hook_perf=json.dumps(hook_perf),
                           time_perf=json.dumps(time_perf),
                           insights=insights,
                           days=days)


# ── Calendar ──

@app.route("/calendar")
def calendar_page():
    today = date.today()
    start_of_week = today - timedelta(days=today.weekday())
    end_of_week = start_of_week + timedelta(days=6)

    week_offset = request.args.get("week", 0, type=int)
    start_of_week += timedelta(weeks=week_offset)
    end_of_week += timedelta(weeks=week_offset)

    posts = models.get_calendar_posts(start_of_week.isoformat(), end_of_week.isoformat())

    # Organize by day
    calendar_data = {}
    for i in range(7):
        day = start_of_week + timedelta(days=i)
        day_str = day.isoformat()
        calendar_data[day_str] = {
            "date": day,
            "day_name": day.strftime("%A"),
            "morning": [],
            "evening": []
        }

    for p in posts:
        post_date = p.get("scheduled_date") or p["created_at"][:10]
        if post_date in calendar_data:
            calendar_data[post_date][p["slot"]].append(p)

    return render_template("calendar.html",
                           calendar=calendar_data,
                           week_offset=week_offset,
                           start_date=start_of_week,
                           end_date=end_of_week)


# ── History ──

@app.route("/history")
def history_page():
    search = request.args.get("search", "")
    pillar = request.args.get("pillar", "")
    status = request.args.get("status", "")
    page = request.args.get("page", 1, type=int)
    per_page = 20

    posts = models.get_all_posts(
        limit=per_page, offset=(page - 1) * per_page,
        search=search or None, pillar=pillar or None, status=status or None
    )

    # Get feedback for each post
    for p in posts:
        p["feedback"] = models.get_feedback_for_post(p["id"])

    total = models.get_post_count()
    return render_template("history.html",
                           posts=posts, search=search, pillar=pillar,
                           status=status, page=page, per_page=per_page,
                           total=total, pillars=config.PILLARS)


# ── Documents / Lead Magnets ──

@app.route("/documents")
def documents_page():
    docs = models.get_all_documents()
    return render_template("documents.html", documents=docs)


@app.route("/api/documents/generate", methods=["POST"])
def api_generate_document():
    data = request.json
    topic = data.get("topic", "")
    target_audience = data.get("target_audience", "Business leaders and professionals")
    num_pages = int(data.get("num_pages", 15))
    num_pages = max(10, min(25, num_pages))

    doc_id = models.create_document(
        title=f"Generating: {topic[:80]}",
        topic=topic,
        target_audience=target_audience,
        num_pages=num_pages
    )

    from core.doc_generator import generate_document
    try:
        result = generate_document(doc_id, topic, target_audience, num_pages)
        doc = models.get_document(doc_id)
        return jsonify({"success": True, "document": doc})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/documents/<int:doc_id>/download")
def download_document(doc_id):
    doc = models.get_document(doc_id)
    if not doc or not doc.get("file_path"):
        return jsonify({"error": "Document not found"}), 404
    safe_title = "".join(c for c in doc.get("title", "document") if c.isalnum() or c in " _-").strip()
    return send_from_directory(
        config.DOCUMENTS_DIR, doc["file_path"],
        as_attachment=True,
        download_name=f"{safe_title or 'document'}.pdf"
    )


@app.route("/api/documents/<int:doc_id>", methods=["DELETE"])
def delete_document(doc_id):
    models.delete_document(doc_id)
    return jsonify({"success": True})


# ── Settings ──

@app.route("/settings", methods=["GET", "POST"])
def settings_page():
    if request.method == "POST":
        # Save generation method
        gen_method = request.form.get("generation_method", "agent_sdk")
        models.set_setting("generation_method", gen_method)

        api_key = request.form.get("api_key", "")
        if api_key:
            models.set_setting("anthropic_api_key", api_key)
            import os
            env_path = os.path.join(os.path.dirname(__file__), ".env")
            lines = []
            if os.path.exists(env_path):
                with open(env_path, "r") as f:
                    lines = f.readlines()
            with open(env_path, "w") as f:
                found = False
                for line in lines:
                    if line.startswith("ANTHROPIC_API_KEY="):
                        f.write(f"ANTHROPIC_API_KEY={api_key}\n")
                        found = True
                    else:
                        f.write(line)
                if not found:
                    f.write(f"ANTHROPIC_API_KEY={api_key}\n")

        creators = request.form.get("creators", "")
        if creators:
            models.set_setting("creators", creators)

        feeds = request.form.get("feeds", "")
        if feeds:
            models.set_setting("feeds", feeds)

        flash("Settings saved successfully!", "success")
        return redirect(url_for("settings_page"))

    current_key = models.get_setting("anthropic_api_key", config.ANTHROPIC_API_KEY)
    creators = models.get_setting("creators", json.dumps(config.DEFAULT_CREATORS))
    feeds = models.get_setting("feeds", json.dumps(config.NEWS_FEEDS))
    generation_method = models.get_setting("generation_method", "agent_sdk")

    return render_template("settings.html",
                           api_key=current_key,
                           creators=creators,
                           feeds=feeds,
                           generation_method=generation_method)


if __name__ == "__main__":
    app.run(debug=False, port=5000)
