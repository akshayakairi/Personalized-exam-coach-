from flask import Flask, request, jsonify
from flask_cors import CORS
from database import init_db, get_connection
import json
import os

# ── If you use Claude AI for /chat and /analyze-ai, set your key here ──
# from anthropic import Anthropic
# claude = Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

app = Flask(__name__)
CORS(app)
init_db()

# ═══════════════════════════════════════════════════════
#  TOPIC SUGGESTIONS  (matches frontend TOPICS object)
# ═══════════════════════════════════════════════════════
TOPIC_SUGGESTIONS = {
    "JEE Advanced": {
        "Physics":     ["Electrostatics", "Optics", "Current Electricity", "Magnetic Effects",
                        "Thermodynamics", "Waves & Sound", "Modern Physics", "Gravitation",
                        "Fluid Mechanics", "Rotational Motion"],
        "Chemistry":   ["Coordination Compounds", "Organic Reaction Mechanisms", "Chemical Bonding",
                        "Electrochemistry", "Solid State", "Surface Chemistry", "Polymers",
                        "Biomolecules", "p-Block Elements", "d-Block Elements"],
        "Mathematics": ["Calculus", "Probability & Statistics", "Vectors & 3D", "Conic Sections",
                        "Complex Numbers", "Matrices & Determinants", "Differential Equations",
                        "Trigonometry", "Permutation & Combination", "Sequences & Series"]
    },
    "JEE Mains": {
        "Physics":     ["Mechanics", "Electrostatics", "Optics", "Magnetic Effects", "Modern Physics",
                        "Thermodynamics", "Current Electricity", "Waves", "Semiconductor Devices",
                        "Communication Systems"],
        "Chemistry":   ["Organic Chemistry", "Inorganic Chemistry", "Chemical Bonding", "Electrochemistry",
                        "Thermodynamics", "Equilibrium", "s-Block", "p-Block", "d-Block", "Coordination"],
        "Mathematics": ["Calculus", "Algebra", "Coordinate Geometry", "Trigonometry", "Statistics",
                        "Vectors", "3D Geometry", "Sets & Functions", "Complex Numbers", "Matrices"]
    },
    "NEET UG": {
        "Physics":     ["Mechanics", "Thermodynamics", "Optics", "Current Electricity", "Magnetic Effects",
                        "Modern Physics", "Waves", "Electrostatics", "Kinematics", "Gravitation"],
        "Chemistry":   ["Organic Chemistry", "Inorganic Chemistry", "Chemical Bonding", "Electrochemistry",
                        "Thermodynamics", "Equilibrium", "Polymers", "Biomolecules", "s-Block", "p-Block"],
        "Biology":     ["Cell Biology & Division", "Genetics & Heredity", "Evolution", "Human Physiology",
                        "Plant Physiology", "Ecology", "Reproduction", "Biotechnology",
                        "Molecular Biology", "Animal Kingdom"]
    }
}


# ═══════════════════════════════════════════════════════
#  HELPER: performance category from percentage
# ═══════════════════════════════════════════════════════
def get_performance(pct):
    if pct >= 85:
        return "Excellent", "Top 5% Rank"
    elif pct >= 70:
        return "Good", "Top 20% Rank"
    elif pct >= 50:
        return "Average", "Top 40% Rank"
    else:
        return "Needs Serious Improvement", "Below Top 50%"


# ═══════════════════════════════════════════════════════
#  HELPER: auto-detect weak topics from scores
# ═══════════════════════════════════════════════════════
def detect_weak_topics(subjects_scores, exam_type):
    """
    subjects_scores: dict  e.g. {"Physics": 45, "Chemistry": 72, "Mathematics": 60}
    Returns list of dicts with subject, topic, priority
    """
    exam_topics = TOPIC_SUGGESTIONS.get(exam_type, TOPIC_SUGGESTIONS["JEE Advanced"])
    weak = []
    for subject, score in subjects_scores.items():
        if score < 70 and subject in exam_topics:
            topics = exam_topics[subject]
            if score < 40:
                priority = "high"
                n_topics = 4
            elif score < 55:
                priority = "high"
                n_topics = 3
            else:
                priority = "medium"
                n_topics = 2
            for topic in topics[:n_topics]:
                weak.append({"subject": subject, "topic": topic, "priority": priority, "score": score})
    return weak


# ═══════════════════════════════════════════════════════
#  HELPER: build a 7-day study plan from weak topics
# ═══════════════════════════════════════════════════════
def build_study_plan(weak_topics, subjects_scores):
    DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    TASKS_TEMPLATE = [
        {"title": "Theory & Concept Reading",   "desc": "Study from NCERT + reference book",         "dur": "1.5h", "type": "theory"},
        {"title": "Solved Examples",             "desc": "Go through 15 solved examples",             "dur": "1h",   "type": "theory"},
        {"title": "Previous Year Questions",     "desc": "Solve 25 PYQs from 2015–2024",              "dur": "1.5h", "type": "practice"},
        {"title": "Formula Sheet + Notes",       "desc": "Create a 1-page formula sheet",             "dur": "30m",  "type": "revision"},
    ]
    HOURS = [4, 3.5, 5, 4, 4.5, 3, 2.5]
    TIPS = {
        "Physics":     "Visualize every concept with a diagram. Draw field lines, circuits, and free-body diagrams!",
        "Chemistry":   "Focus on reaction mechanisms step by step. Understanding WHY beats memorising every time.",
        "Mathematics": "Practice 5 problems daily. Speed and accuracy come from repeated exposure.",
        "Biology":     "Connect everything to the living body. Create memory maps linking concepts."
    }

    plan = []
    # Pad to 7 days if fewer weak topics
    topics = list(weak_topics)
    while len(topics) < 7:
        for s, score in subjects_scores.items():
            if len(topics) < 7:
                topics.append({"subject": s, "topic": "Revision & Mixed Practice", "priority": "medium", "score": score})

    for i, day in enumerate(DAYS):
        item = topics[i] if i < len(topics) else {"subject": "Mathematics", "topic": "Revision", "priority": "low"}
        tasks = [dict(t, desc=f"{t['desc']} on {item['topic']}") for t in TASKS_TEMPLATE]
        plan.append({
            "day_number": i + 1,
            "day_name":   day,
            "subject":    item["subject"],
            "focus_topic": item["topic"],
            "hours":      HOURS[i],
            "tasks":      json.dumps(tasks),
            "tip":        TIPS.get(item["subject"], "Stay focused and take short breaks every 45 minutes!")
        })
    return plan


# ═══════════════════════════════════════════════════════
#  ROUTE: Health check
# ═══════════════════════════════════════════════════════
@app.route('/')
def home():
    return jsonify({"status": "ok", "message": "ExamEdge Backend is running! 🚀"})


# ═══════════════════════════════════════════════════════
#  ROUTE: Register Student  (called from onboarding Step 1)
#  POST /register
#  Body: { name, exam_type, exam_date, prep_level, target }
#  Returns: { student_id, name }
# ═══════════════════════════════════════════════════════
@app.route('/register', methods=['POST'])
def register():
    data = request.json or {}
    name       = data.get('name', '').strip()
    exam_type  = data.get('exam_type', 'JEE Advanced')
    exam_date  = data.get('exam_date', '')
    prep_level = data.get('prep_level', 'Intermediate')
    target     = data.get('target', '')

    if not name:
        return jsonify({"error": "Name is required"}), 400

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO students (name, exam_type, exam_date, prep_level, target) VALUES (?, ?, ?, ?, ?)",
        (name, exam_type, exam_date, prep_level, target)
    )
    student_id = cursor.lastrowid
    conn.commit()
    conn.close()

    return jsonify({"student_id": student_id, "name": name, "message": "Student registered successfully!"})


# ═══════════════════════════════════════════════════════
#  ROUTE: Get Student Profile
#  GET /student/<student_id>
# ═══════════════════════════════════════════════════════
@app.route('/student/<int:student_id>', methods=['GET'])
def get_student(student_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM students WHERE id = ?", (student_id,))
    row = cursor.fetchone()
    conn.close()
    if not row:
        return jsonify({"error": "Student not found"}), 404
    return jsonify(dict(row))


# ═══════════════════════════════════════════════════════
#  ROUTE: Analyze Mock Test + Save + Generate Plan
#  POST /analyze
#  Body: { student_id, test_name, test_date, physics, chemistry,
#           math, biology(optional), total_marks, rank_obtained }
#  Returns: full analysis + timetable + weak topics + study plan
# ═══════════════════════════════════════════════════════
@app.route('/analyze', methods=['POST'])
def analyze():
    data = request.json or {}

    student_id    = data.get('student_id')
    exam_type     = data.get('exam_type', 'JEE Advanced')
    test_name     = data.get('test_name', 'Mock Test')
    test_date     = data.get('test_date', '')
    physics       = float(data.get('physics', 0))
    chemistry     = float(data.get('chemistry', 0))
    math          = float(data.get('math', 0))
    biology       = float(data.get('biology', 0))
    total_marks   = float(data.get('total_marks', 360))
    rank_obtained = data.get('rank_obtained')

    # Build subject dict based on exam type
    if exam_type == 'NEET UG':
        subjects = {"Physics": physics, "Chemistry": chemistry, "Biology": biology}
        total_scored = physics + chemistry + biology
    else:
        subjects = {"Physics": physics, "Chemistry": chemistry, "Mathematics": math}
        total_scored = physics + chemistry + math

    # Convert raw marks to percentages
    num_subjects = len(subjects)
    per_subject_max = total_marks / num_subjects
    subjects_pct = {s: round((v / per_subject_max) * 100, 1) for s, v in subjects.items()}
    percentage = round(sum(subjects_pct.values()) / num_subjects, 2)
    performance, rank_prediction = get_performance(percentage)

    # Priority & recommended topics
    priority = {}
    recommended_topics = {}
    weak_subjects = []
    strong_subjects = []
    exam_topics = TOPIC_SUGGESTIONS.get(exam_type, TOPIC_SUGGESTIONS["JEE Advanced"])

    for subject, pct in subjects_pct.items():
        if pct < 40:
            weak_subjects.append(subject)
            priority[subject] = 3
            recommended_topics[subject] = exam_topics.get(subject, [])[:4]
        elif pct < 70:
            priority[subject] = 2
            recommended_topics[subject] = exam_topics.get(subject, [])[:2]
        else:
            strong_subjects.append(subject)
            priority[subject] = 1
            recommended_topics[subject] = ["Advanced Practice & Mock Tests"]

    # Study hours
    base_hours   = 4
    extra_hours  = len(weak_subjects) * 1.5
    total_hours  = base_hours + extra_hours

    # Timetable
    days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
    sorted_subjects = sorted(priority.items(), key=lambda x: x[1], reverse=True)
    timetable = {}
    for day in days:
        timetable[day] = {}
        remaining = total_hours
        for subject, score in sorted_subjects:
            if remaining <= 0:
                break
            hrs = 2 if score == 3 else 1.5 if score == 2 else 1
            hrs = min(hrs, remaining)
            timetable[day][subject] = hrs
            remaining -= hrs

    # Mock test strategy
    mock_strategy = (
        "Take 3 full-length mock tests per week."
        if percentage >= 75 else
        "Focus on topic-wise practice before attempting full mock tests."
    )

    # Detect weak topics
    auto_weak = detect_weak_topics(subjects_pct, exam_type)

    # Build 7-day study plan
    study_plan = build_study_plan(auto_weak, subjects_pct)

    # ── Save to DB ───────────────────────────────────
    conn = get_connection()
    cursor = conn.cursor()

    # Save test record
    cursor.execute("""
        INSERT INTO test_records
            (student_id, test_name, test_date, physics, chemistry, math, biology,
             total_scored, total_marks, percentage, rank_obtained, performance)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (student_id, test_name, test_date, physics, chemistry, math, biology,
          total_scored, total_marks, percentage, rank_obtained, performance))
    test_id = cursor.lastrowid

    # Save weak topics (clear old ones first if student_id provided)
    if student_id:
        cursor.execute("DELETE FROM weak_topics WHERE student_id = ? AND source = 'auto'", (student_id,))
        for wt in auto_weak:
            cursor.execute("""
                INSERT INTO weak_topics (student_id, subject, topic, score, priority, source)
                VALUES (?, ?, ?, ?, ?, 'auto')
            """, (student_id, wt['subject'], wt['topic'], wt['score'], wt['priority']))

        # Save study plan (clear old plan)
        cursor.execute("DELETE FROM study_plans WHERE student_id = ?", (student_id,))
        for day in study_plan:
            cursor.execute("""
                INSERT INTO study_plans
                    (student_id, day_number, day_name, subject, focus_topic, hours, tasks, tip)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (student_id, day['day_number'], day['day_name'], day['subject'],
                  day['focus_topic'], day['hours'], day['tasks'], day['tip']))

        # Save progress snapshot
        cursor.execute("""
            INSERT INTO progress_snapshots
                (student_id, week_number, physics_pct, chemistry_pct, math_pct, biology_pct, overall_pct, snapshot_date)
            VALUES (?, (SELECT COALESCE(MAX(week_number),0)+1 FROM progress_snapshots WHERE student_id=?),
                    ?, ?, ?, ?, ?, ?)
        """, (student_id, student_id,
              subjects_pct.get('Physics', 0),
              subjects_pct.get('Chemistry', 0),
              subjects_pct.get('Mathematics', subjects_pct.get('Math', 0)),
              subjects_pct.get('Biology', 0),
              percentage, test_date))

    conn.commit()
    conn.close()

    return jsonify({
        "test_id":                    test_id if student_id else None,
        "percentage":                 percentage,
        "performance_category":       performance,
        "weak_subjects":              weak_subjects,
        "strong_subjects":            strong_subjects,
        "priority_score":             priority,
        "recommended_topics":         recommended_topics,
        "rank_prediction":            rank_prediction,
        "recommended_daily_study_hours": total_hours,
        "mock_test_strategy":         mock_strategy,
        "timetable":                  timetable,
        "auto_detected_weak_topics":  auto_weak,
        "study_plan":                 study_plan
    })


# ═══════════════════════════════════════════════════════
#  ROUTE: Save Weak Topics Manually  (from onboarding Step 3)
#  POST /weak-topics
#  Body: { student_id, topics: [{subject, topic}] }
# ═══════════════════════════════════════════════════════
@app.route('/weak-topics', methods=['POST'])
def save_weak_topics():
    data = request.json or {}
    student_id = data.get('student_id')
    topics     = data.get('topics', [])

    if not student_id or not topics:
        return jsonify({"error": "student_id and topics are required"}), 400

    conn = get_connection()
    cursor = conn.cursor()
    # Remove old manual entries
    cursor.execute("DELETE FROM weak_topics WHERE student_id = ? AND source = 'manual'", (student_id,))
    for t in topics:
        cursor.execute("""
            INSERT INTO weak_topics (student_id, subject, topic, priority, source)
            VALUES (?, ?, ?, 'high', 'manual')
        """, (student_id, t.get('subject', ''), t.get('topic', '')))
    conn.commit()
    conn.close()
    return jsonify({"message": f"{len(topics)} weak topics saved!"})


# ═══════════════════════════════════════════════════════
#  ROUTE: Get Weak Topics
#  GET /weak-topics/<student_id>
# ═══════════════════════════════════════════════════════
@app.route('/weak-topics/<int:student_id>', methods=['GET'])
def get_weak_topics(student_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM weak_topics WHERE student_id = ? ORDER BY priority DESC", (student_id,))
    rows = cursor.fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


# ═══════════════════════════════════════════════════════
#  ROUTE: Get Study Plan
#  GET /study-plan/<student_id>
# ═══════════════════════════════════════════════════════
@app.route('/study-plan/<int:student_id>', methods=['GET'])
def get_study_plan(student_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM study_plans WHERE student_id = ? ORDER BY day_number", (student_id,))
    rows = cursor.fetchall()
    conn.close()
    plan = []
    for r in rows:
        row_dict = dict(r)
        # Parse tasks JSON string back to list
        try:
            row_dict['tasks'] = json.loads(row_dict['tasks']) if row_dict['tasks'] else []
        except:
            row_dict['tasks'] = []
        plan.append(row_dict)
    return jsonify(plan)


# ═══════════════════════════════════════════════════════
#  ROUTE: Update Task Progress (checkbox tick on plan page)
#  POST /task-progress
#  Body: { student_id, plan_id, task_index, is_done }
# ═══════════════════════════════════════════════════════
@app.route('/task-progress', methods=['POST'])
def update_task_progress():
    data       = request.json or {}
    student_id = data.get('student_id')
    plan_id    = data.get('plan_id')
    task_index = data.get('task_index')
    is_done    = int(data.get('is_done', 0))

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO task_progress (student_id, plan_id, task_index, is_done)
        VALUES (?, ?, ?, ?)
        ON CONFLICT DO UPDATE SET is_done = ?, updated_at = CURRENT_TIMESTAMP
    """, (student_id, plan_id, task_index, is_done, is_done))
    conn.commit()
    conn.close()
    return jsonify({"message": "Progress updated!"})


# ═══════════════════════════════════════════════════════
#  ROUTE: Get all Test Records for a student
#  GET /tests/<student_id>
# ═══════════════════════════════════════════════════════
@app.route('/tests/<int:student_id>', methods=['GET'])
def get_tests(student_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT * FROM test_records
        WHERE student_id = ?
        ORDER BY created_at DESC
    """, (student_id,))
    rows = cursor.fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


# ═══════════════════════════════════════════════════════
#  ROUTE: Chat with AI Coach  (AI Coach page)
#  POST /chat
#  Body: { student_id, message, history: [{role, content}] }
#  Returns: { reply }
#  NOTE: calls Anthropic Claude API — needs ANTHROPIC_API_KEY env var
# ═══════════════════════════════════════════════════════
@app.route('/chat', methods=['POST'])
def chat():
    data       = request.json or {}
    student_id = data.get('student_id')
    message    = data.get('message', '').strip()
    history    = data.get('history', [])  # [{role, content}] last N messages

    if not message:
        return jsonify({"error": "Message is required"}), 400

    # ── Fetch student profile for personalisation ──
    student = {}
    weak_topics_list = []
    if student_id:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM students WHERE id = ?", (student_id,))
        row = cursor.fetchone()
        if row:
            student = dict(row)
        cursor.execute("SELECT subject, topic FROM weak_topics WHERE student_id = ?", (student_id,))
        weak_topics_list = [f"{r['subject']}: {r['topic']}" for r in cursor.fetchall()]
        conn.close()

    # ── System prompt ──
    system_prompt = f"""You are ExamEdge AI, a personalized entrance exam coach for Indian competitive exams.

Student Profile:
- Name: {student.get('name', 'Student')}
- Target Exam: {student.get('exam_type', 'JEE Advanced')}
- Preparation Level: {student.get('prep_level', 'Intermediate')}
- Target: {student.get('target', 'Not specified')}
- Weak Topics: {', '.join(weak_topics_list) if weak_topics_list else 'Not specified'}

Guidelines:
- Address the student by their first name.
- Tailor everything to {student.get('exam_type','JEE Advanced')}.
- When explaining topics include key concepts, important formulas, common mistakes, exam tips.
- Be encouraging but realistic.
- Keep responses clear and well structured."""

    # ── Call Anthropic Claude ──
    try:
        api_key = os.getenv("ANTHROPIC_API_KEY")
        if not api_key:
            raise ValueError("ANTHROPIC_API_KEY not set in environment")

        import anthropic
        client = anthropic.Anthropic(api_key=api_key)

        messages = [*history[-8:], {"role": "user", "content": message}]
        response = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=1000,
            system=system_prompt,
            messages=messages
        )
        reply = response.content[0].text

        # ── Save to chat history ──
        if student_id:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("INSERT INTO chat_history (student_id, role, message) VALUES (?, 'user', ?)", (student_id, message))
            cursor.execute("INSERT INTO chat_history (student_id, role, message) VALUES (?, 'assistant', ?)", (student_id, reply))
            conn.commit()
            conn.close()

        return jsonify({"reply": reply})

    except Exception as e:
        return jsonify({"error": str(e), "reply": "AI coach is temporarily unavailable. Please try again later."}), 500


# ═══════════════════════════════════════════════════════
#  ROUTE: Get Chat History
#  GET /chat/<student_id>?limit=20
# ═══════════════════════════════════════════════════════
@app.route('/chat/<int:student_id>', methods=['GET'])
def get_chat_history(student_id):
    limit = int(request.args.get('limit', 20))
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT role, message, created_at FROM chat_history
        WHERE student_id = ?
        ORDER BY created_at DESC LIMIT ?
    """, (student_id, limit))
    rows = cursor.fetchall()
    conn.close()
    return jsonify([dict(r) for r in reversed(rows)])


# ═══════════════════════════════════════════════════════
#  ROUTE: Progress / Analytics
#  GET /progress/<student_id>
#  Returns: score trend data, mastery levels, streaks
# ═══════════════════════════════════════════════════════
@app.route('/progress/<int:student_id>', methods=['GET'])
def get_progress(student_id):
    conn = get_connection()
    cursor = conn.cursor()

    # Score trend across weeks
    cursor.execute("""
        SELECT week_number, physics_pct, chemistry_pct, math_pct, biology_pct,
               overall_pct, snapshot_date
        FROM progress_snapshots
        WHERE student_id = ?
        ORDER BY week_number ASC
    """, (student_id,))
    snapshots = [dict(r) for r in cursor.fetchall()]

    # Latest test scores
    cursor.execute("""
        SELECT physics, chemistry, math, biology, percentage, test_date, test_name
        FROM test_records
        WHERE student_id = ?
        ORDER BY created_at DESC LIMIT 1
    """, (student_id,))
    latest = cursor.fetchone()

    # Weak topics
    cursor.execute("SELECT subject, topic, priority FROM weak_topics WHERE student_id = ?", (student_id,))
    weak = [dict(r) for r in cursor.fetchall()]

    # Completed tasks count
    cursor.execute("""
        SELECT COUNT(*) as total, SUM(is_done) as done
        FROM task_progress WHERE student_id = ?
    """, (student_id,))
    task_row = cursor.fetchone()

    conn.close()
    return jsonify({
        "score_trend":    snapshots,
        "latest_scores":  dict(latest) if latest else {},
        "weak_topics":    weak,
        "tasks_total":    task_row['total'] if task_row else 0,
        "tasks_done":     int(task_row['done']) if task_row and task_row['done'] else 0
    })


# ═══════════════════════════════════════════════════════
#  ROUTE: Leaderboard  (mock data — replace with real batch)
#  GET /leaderboard?exam_type=JEE Advanced
# ═══════════════════════════════════════════════════════
@app.route('/leaderboard', methods=['GET'])
def leaderboard():
    exam_type = request.args.get('exam_type', 'JEE Advanced')
    # For hackathon: return top students from test_records
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT s.name, MAX(t.total_scored) as best_score, MAX(t.percentage) as best_pct
        FROM students s
        JOIN test_records t ON t.student_id = s.id
        WHERE s.exam_type = ?
        GROUP BY s.id
        ORDER BY best_score DESC
        LIMIT 25
    """, (exam_type,))
    rows = cursor.fetchall()
    conn.close()

    board = [{"rank": i+1, "name": dict(r)['name'],
              "score": dict(r)['best_score'], "pct": dict(r)['best_pct']}
             for i, r in enumerate(rows)]
    return jsonify(board)


# ═══════════════════════════════════════════════════════
#  ROUTE: Dashboard summary  (single call for dashboard page)
#  GET /dashboard/<student_id>
# ═══════════════════════════════════════════════════════
@app.route('/dashboard/<int:student_id>', methods=['GET'])
def dashboard(student_id):
    conn = get_connection()
    cursor = conn.cursor()

    # Student info
    cursor.execute("SELECT * FROM students WHERE id = ?", (student_id,))
    student = dict(cursor.fetchone() or {})

    # Latest test
    cursor.execute("""
        SELECT * FROM test_records WHERE student_id = ?
        ORDER BY created_at DESC LIMIT 1
    """, (student_id,))
    latest_test = dict(cursor.fetchone() or {})

    # Weak topics
    cursor.execute("SELECT * FROM weak_topics WHERE student_id = ?", (student_id,))
    weak_topics = [dict(r) for r in cursor.fetchall()]

    # Today's plan (day based on how many days since plan was created)
    cursor.execute("SELECT * FROM study_plans WHERE student_id = ? ORDER BY day_number", (student_id,))
    plan_rows = cursor.fetchall()
    plan = []
    for r in plan_rows:
        row_dict = dict(r)
        try:
            row_dict['tasks'] = json.loads(row_dict['tasks']) if row_dict['tasks'] else []
        except:
            row_dict['tasks'] = []
        plan.append(row_dict)

    # Task completion
    cursor.execute("""
        SELECT COUNT(*) as total, SUM(is_done) as done
        FROM task_progress WHERE student_id = ?
    """, (student_id,))
    task_row = cursor.fetchone()

    conn.close()
    return jsonify({
        "student":       student,
        "latest_test":   latest_test,
        "weak_topics":   weak_topics,
        "study_plan":    plan,
        "tasks_total":   task_row['total'] if task_row else 0,
        "tasks_done":    int(task_row['done']) if task_row and task_row['done'] else 0
    })


# ═══════════════════════════════════════════════════════
if __name__ == '__main__':
    print("🚀 Starting ExamEdge Backend...")
    print("📍 Routes available:")
    for rule in app.url_map.iter_rules():
        print(f"   {rule.methods} {rule}")
    app.run(host="127.0.0.1", port=5000, debug=True)
