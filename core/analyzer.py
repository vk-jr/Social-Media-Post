"""
Performance Analyzer — The Learning Engine

Processes feedback data to identify patterns and improve future post generation.
Updates performance_insights table which feeds into the generation prompt.
"""

from core import models


def _calc_engagement_score(feedback):
    """Weighted engagement score: comments worth 3x, shares worth 5x."""
    return feedback.get("likes", 0) + feedback.get("comments", 0) * 3 + feedback.get("shares", 0) * 5


def update_template_insights():
    """Analyze which templates perform best."""
    perf = models.get_template_performance()
    for row in perf:
        if row["template_used"]:
            models.update_insight(
                "template",
                row["template_used"],
                row["avg_engagement"],
                row["count"]
            )


def update_hook_insights():
    """Analyze which hook types perform best."""
    perf = models.get_hook_performance()
    for row in perf:
        if row["hook_type"]:
            models.update_insight(
                "hook",
                row["hook_type"],
                row["avg_engagement"],
                row["count"]
            )


def update_pillar_insights():
    """Analyze which content pillars perform best."""
    perf = models.get_pillar_performance()
    for row in perf:
        if row["topic_pillar"]:
            models.update_insight(
                "pillar",
                row["topic_pillar"],
                row["avg_engagement"],
                row["count"]
            )


def update_time_insights():
    """Analyze which posting times perform best."""
    perf = models.get_time_performance()
    for row in perf:
        key = f"{row.get('day_name', 'Unknown')} {row.get('slot', 'unknown')}"
        models.update_insight(
            "time",
            key,
            row["avg_engagement"],
            row["count"]
        )


def update_length_insights():
    """Analyze optimal post length buckets."""
    all_fb = models.get_all_feedback(limit=100)
    if not all_fb:
        return

    # Bucket by character count ranges
    buckets = {
        "short (< 800)": {"total": 0, "count": 0},
        "medium (800-1200)": {"total": 0, "count": 0},
        "optimal (1200-1600)": {"total": 0, "count": 0},
        "long (1600-2000)": {"total": 0, "count": 0},
        "very long (2000+)": {"total": 0, "count": 0},
    }

    for fb in all_fb:
        content = fb.get("content", "")
        char_count = len(content) if content else 0
        engagement = fb.get("likes", 0) + fb.get("comments", 0) * 3 + fb.get("shares", 0) * 5

        if char_count < 800:
            bucket = "short (< 800)"
        elif char_count < 1200:
            bucket = "medium (800-1200)"
        elif char_count < 1600:
            bucket = "optimal (1200-1600)"
        elif char_count < 2000:
            bucket = "long (1600-2000)"
        else:
            bucket = "very long (2000+)"

        buckets[bucket]["total"] += engagement
        buckets[bucket]["count"] += 1

    for bucket_name, data in buckets.items():
        if data["count"] > 0:
            models.update_insight(
                "length",
                bucket_name,
                data["total"] / data["count"],
                data["count"]
            )


def update_spice_insights():
    """Analyze which spice levels perform best."""
    all_fb = models.get_all_feedback(limit=100)
    if not all_fb:
        return

    spice_buckets = {}
    for fb in all_fb:
        # We need to look up the post's spice level
        post = models.get_post(fb["post_id"])
        if not post:
            continue
        spice = post.get("spice_level", 3)
        engagement = fb.get("likes", 0) + fb.get("comments", 0) * 3 + fb.get("shares", 0) * 5

        key = f"level_{spice}"
        if key not in spice_buckets:
            spice_buckets[key] = {"total": 0, "count": 0}
        spice_buckets[key]["total"] += engagement
        spice_buckets[key]["count"] += 1

    for key, data in spice_buckets.items():
        if data["count"] > 0:
            models.update_insight(
                "spice",
                key,
                data["total"] / data["count"],
                data["count"]
            )


def generate_text_insights():
    """Generate human-readable insights for the analytics page."""
    insights = []

    template_perf = models.get_template_performance()
    if len(template_perf) >= 2:
        best = template_perf[0]
        worst = template_perf[-1]
        if best["avg_engagement"] > 0 and worst["avg_engagement"] > 0:
            ratio = best["avg_engagement"] / worst["avg_engagement"]
            insights.append(
                f"Your \"{best['template_used']}\" posts get {ratio:.1f}x more engagement "
                f"than \"{worst['template_used']}\" posts."
            )

    hook_perf = models.get_hook_performance()
    if hook_perf:
        best = hook_perf[0]
        insights.append(f"\"{best['hook_type']}\" hooks drive the most engagement (score: {best['avg_engagement']:.0f}).")

    pillar_perf = models.get_pillar_performance()
    if pillar_perf:
        best = pillar_perf[0]
        insights.append(f"Your audience responds best to \"{best['topic_pillar']}\" content.")

    time_perf = models.get_time_performance()
    if time_perf:
        best = time_perf[0]
        insights.append(f"Your best performing slot is {best.get('day_name', 'Unknown')} {best.get('slot', '')}.")

    return insights


def update_all_insights():
    """Run all insight updates. Called after each feedback submission."""
    update_template_insights()
    update_hook_insights()
    update_pillar_insights()
    update_time_insights()
    update_length_insights()
    update_spice_insights()
