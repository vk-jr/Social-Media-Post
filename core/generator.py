import json
import os
import random
import config
from core import models


PROMPTS_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "prompts")


def _load_prompt(filename):
    path = os.path.join(PROMPTS_DIR, filename)
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def _build_performance_context():
    """Build performance context from past feedback data."""
    template_perf = models.get_template_performance()
    hook_perf = models.get_hook_performance()
    pillar_perf = models.get_pillar_performance()
    all_feedback = models.get_all_feedback(limit=30)

    if not all_feedback:
        return "No performance data yet. Use default settings for all parameters."

    lines = [f"Based on your last {len(all_feedback)} reviewed posts:\n"]

    if template_perf:
        best = template_perf[0]
        worst = template_perf[-1] if len(template_perf) > 1 else None
        lines.append(f"- Best performing template: \"{best['template_used']}\" (avg engagement: {best['avg_engagement']:.0f}, {best['count']} posts)")
        if worst and worst["template_used"] != best["template_used"]:
            lines.append(f"- Lowest performing template: \"{worst['template_used']}\" (avg engagement: {worst['avg_engagement']:.0f}, {worst['count']} posts)")

    if hook_perf:
        best = hook_perf[0]
        lines.append(f"- Best hook type: \"{best['hook_type']}\" (avg engagement: {best['avg_engagement']:.0f})")

    if pillar_perf:
        best = pillar_perf[0]
        lines.append(f"- Top content pillar: \"{best['topic_pillar']}\" (avg engagement: {best['avg_engagement']:.0f})")

    worked_notes = [f["what_worked"] for f in all_feedback if f.get("what_worked")]
    didnt_notes = [f["what_didnt"] for f in all_feedback if f.get("what_didnt")]

    if worked_notes:
        lines.append(f"\nWhat has worked well (from your feedback):")
        for note in worked_notes[:5]:
            lines.append(f"  - {note}")

    if didnt_notes:
        lines.append(f"\nWhat hasn't worked (from your feedback):")
        for note in didnt_notes[:5]:
            lines.append(f"  - {note}")

    avg_likes = sum(f.get("likes", 0) for f in all_feedback) / len(all_feedback)
    avg_comments = sum(f.get("comments", 0) for f in all_feedback) / len(all_feedback)
    avg_shares = sum(f.get("shares", 0) for f in all_feedback) / len(all_feedback)
    lines.append(f"\nAverage metrics: {avg_likes:.0f} likes, {avg_comments:.0f} comments, {avg_shares:.0f} shares per post")

    return "\n".join(lines)


def _pick_templates(requested_template):
    """Pick morning and evening templates, ensuring variety."""
    morning_templates = [
        "Hot Take / Contrarian View",
        "Mini Case Study / Client Story",
        "Personal Story + Business Lesson",
        "Data Point → Insight → Action",
        "Myth-Busting",
        "I Was Wrong / Admission",
        "Observation + Prediction",
    ]
    evening_templates = [
        "X Things I Learned About Y",
        "Tool/Trend Breakdown",
        "Question-Led Post",
        "Step-by-Step How-To",
        "Two Types Comparison",
        "Behind the Scenes",
        "Rapid-Fire Quick Thoughts",
    ]
    either_templates = ["Before/After Transformation"]

    if requested_template and requested_template != "Surprise me":
        morning = requested_template
        remaining = [t for t in (evening_templates + either_templates) if t != requested_template]
        evening = random.choice(remaining) if remaining else random.choice(evening_templates)
    else:
        morning = random.choice(morning_templates + either_templates)
        evening = random.choice(evening_templates + either_templates)
        while evening == morning:
            evening = random.choice(evening_templates + either_templates)

    return morning, evening


def _pick_hooks():
    """Randomly pick hook types for morning and evening."""
    hooks = config.HOOK_TYPES
    morning_hook = random.choice(hooks)
    evening_hook = random.choice(hooks)
    while evening_hook == morning_hook:
        evening_hook = random.choice(hooks)
    return morning_hook, evening_hook


def _find_claude_cmd():
    """Find the claude CLI executable path."""
    import shutil
    # Try shutil.which first
    path = shutil.which("claude")
    if path:
        return path
    # Fallback to known npm location on Windows
    npm_path = os.path.expanduser("~/AppData/Roaming/npm/claude.cmd")
    if os.path.exists(npm_path):
        return npm_path
    return "claude"


def _generate_with_agent_sdk(system_prompt, user_message):
    """Generate posts using Claude CLI directly (uses your Claude subscription)."""
    import subprocess
    import tempfile

    full_prompt = f"""You are a LinkedIn ghostwriter. Follow these instructions exactly:

{system_prompt}

---

Now here is today's request:

{user_message}"""

    prompt_file = None
    output_file = None

    try:
        # Write prompt to a temp file
        with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False, encoding="utf-8") as f:
            f.write(full_prompt)
            prompt_file = f.name

        # Separate temp file for output
        with tempfile.NamedTemporaryFile(mode="w", suffix=".out", delete=False) as f:
            output_file = f.name

        # Build clean environment — strip ANTHROPIC_API_KEY so CLI uses subscription login
        env = os.environ.copy()
        env.pop("ANTHROPIC_API_KEY", None)

        # Let cmd.exe handle all piping — avoids Windows file-handle inheritance issues with .cmd files
        cmd = f'type "{prompt_file}" | claude -p --output-format text --max-turns 1 > "{output_file}" 2>&1'
        result = subprocess.run(cmd, shell=True, timeout=600, env=env)

        with open(output_file, "r", encoding="utf-8", errors="replace") as f:
            stdout_text = f.read().strip()

        if result.returncode == 0 and stdout_text:
            return stdout_text
        else:
            raise RuntimeError(f"Claude CLI error (code {result.returncode}): {stdout_text[:300] or 'Empty response'}")

    except subprocess.TimeoutExpired:
        raise RuntimeError("Claude CLI timed out after 600 seconds")
    except FileNotFoundError:
        raise RuntimeError("Claude CLI not found. Install with: npm install -g @anthropic-ai/claude-code")
    finally:
        for f in [prompt_file, output_file]:
            if f and os.path.exists(f):
                try:
                    os.unlink(f)
                except OSError:
                    pass


def _generate_with_api(system_prompt, user_message):
    """Fallback: Generate posts using Claude API directly (requires API key)."""
    import anthropic

    api_key = models.get_setting("anthropic_api_key", "")
    if not api_key or api_key == "your-api-key-here":
        api_key = config.ANTHROPIC_API_KEY
    if not api_key or api_key == "your-api-key-here":
        return None

    client = anthropic.Anthropic(api_key=api_key)
    message = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=16000,
        system=system_prompt,
        messages=[{"role": "user", "content": user_message}],
    )

    return message.content[0].text.strip()


def _parse_response(response_text):
    """Parse JSON response from Claude, handling code fences."""
    text = response_text.strip()

    # Strip code fences if present
    if text.startswith("```"):
        lines = text.split("\n")
        json_lines = []
        in_json = False
        for line in lines:
            if line.startswith("```") and not in_json:
                in_json = True
                continue
            elif line.startswith("```") and in_json:
                break
            elif in_json:
                json_lines.append(line)
        text = "\n".join(json_lines)

    # Try to find JSON object in the text
    start = text.find("{")
    end = text.rfind("}") + 1
    if start != -1 and end > start:
        text = text[start:end]

    return json.loads(text)


def generate_posts(topic, template="Surprise me", pillar="", spice_level=3, mood=""):
    """Generate 2 LinkedIn posts. Uses Agent SDK (subscription) first, falls back to API."""

    # Load all prompt components
    master_prompt = _load_prompt("master_prompt.md")
    templates_lib = _load_prompt("templates.md")
    hooks_lib = _load_prompt("hooks.md")
    humanizer = _load_prompt("humanizer.md")

    # Build performance context
    perf_context = _build_performance_context()
    improvement = _load_prompt("improvement_prompt.md")
    improvement = improvement.replace("{performance_context}", perf_context)

    # Pick templates and hooks
    morning_template, evening_template = _pick_templates(template)
    morning_hook, evening_hook = _pick_hooks()

    # Get trending topics for context
    trending = models.get_trending_topics(limit=5)
    trending_context = ""
    if trending:
        trending_context = "\n\nCurrent trending topics for reference:\n"
        trending_context += "\n".join(f"- {t['title']} (from {t['source']})" for t in trending)

    # Build the user message
    user_message = f"""Generate 2 LinkedIn posts for today.

**Topic/Theme:** {topic}
**Content Pillar:** {pillar or 'Auto-detect from topic'}
**Spice Level:** {spice_level}/5
**Mood/Energy:** {mood or 'Balanced'}

**Morning Post:**
- Use template: "{morning_template}"
- Use hook style: "{morning_hook}"
- Target: 1,300-1,800 characters

**Evening Post:**
- Use template: "{evening_template}"
- Use hook style: "{evening_hook}"
- Target: 800-1,500 characters
{trending_context}

Remember:
- Apply ALL humanizer rules
- Include exactly 3 hashtags per post at the end
- Make posts feel genuinely human — imperfect, opinionated, conversational
- Spice level {spice_level}: {"Safe & professional" if spice_level == 1 else "Mildly provocative" if spice_level == 2 else "Balanced takes" if spice_level == 3 else "Spicy, bold opinions" if spice_level == 4 else "Full controversial — polarizing takes"}
- Return ONLY valid JSON in the exact format specified in the master prompt"""

    # Build system prompt
    system_prompt = f"""{master_prompt}

---

## TEMPLATES LIBRARY (use the specified templates)

{templates_lib}

---

## HOOKS LIBRARY (use the specified hook styles)

{hooks_lib}

---

## HUMANIZER RULES (apply ALL of these)

{humanizer}

---

## PERFORMANCE DATA & LEARNING

{improvement}"""

    # Try Agent SDK first (uses subscription — no API key needed)
    response_text = None
    use_method = models.get_setting("generation_method", "agent_sdk")
    last_error = None

    if use_method in ("agent_sdk", "auto"):
        try:
            response_text = _generate_with_agent_sdk(system_prompt, user_message)
        except Exception as e:
            last_error = str(e)
            print(f"Agent SDK failed ({e}), falling back to API...")
            response_text = None

    # Fallback to direct API if Agent SDK didn't work
    if not response_text and use_method in ("api", "auto", "agent_sdk"):
        try:
            response_text = _generate_with_api(system_prompt, user_message)
        except Exception as e:
            last_error = str(e)
            raise ValueError(f"Generation failed: {e}")

    if not response_text:
        detail = f" Last error: {last_error}" if last_error else ""
        raise ValueError(
            f"Could not generate posts. Make sure Claude Code CLI is installed "
            f"and you're logged in, or add an API key in Settings.{detail}"
        )

    # Parse response
    result = _parse_response(response_text)

    # Ensure correct structure
    for post in result.get("posts", []):
        post.setdefault("template_used", morning_template if post.get("slot") == "morning" else evening_template)
        post.setdefault("hook_type", morning_hook if post.get("slot") == "morning" else evening_hook)
        post.setdefault("hashtags", [])
        post.setdefault("engagement_prediction", "")

    return result
