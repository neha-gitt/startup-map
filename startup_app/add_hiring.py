"""Adds the 'startups that are hiring' feature to your project.

Run it once, from the startup_app folder:   python add_hiring.py

What it does
  1. Edits app.py, schema.sql and four templates (a .bak backup of each is saved first)
  2. Creates templates/hiring.html (the new Hiring page)
  3. Adds two columns (is_hiring, hiring_roles) to the startups table in MySQL
  4. Optionally marks some startups as hiring so you have demo data
It is safe to run twice: files that are already updated are skipped.
"""
import os
import re
import shutil
import sys

HIRING_HTML = '''{% extends "base.html" %}
{% block title %}Hiring now{% endblock %}
{% block content %}
<h2>Startups hiring now</h2>
<form class="filters" method="get" action="{{ url_for('hiring_page') }}">
  <select name="sector"><option value="">All sectors</option>
    {% for s in sectors %}<option value="{{ s }}" {% if sector == s %}selected{% endif %}>{{ s }}</option>{% endfor %}
  </select>
  <button class="btn">Filter</button>
  <a class="btn alt" href="{{ url_for('hiring_page') }}">Reset</a>
</form>
<table>
  <tr><th>Startup</th><th>Sector</th><th>Area</th><th>Open roles</th><th></th></tr>
  {% for s in startups %}
  <tr><td>{{ s.name }}</td><td>{{ s.sector }}</td><td>{{ s.location }}</td>
      <td>{{ s.hiring_roles or "Open roles" }}</td>
      <td style="white-space:nowrap">
        <a href="{{ url_for('map_page', q=s.name) }}">See on map</a>
        {% if s.website and s.website.startswith(("http://", "https://")) %} &nbsp; <a href="{{ s.website }}" target="_blank" rel="noopener">Website</a>{% endif %}
      </td></tr>
  {% else %}
  <tr><td colspan="5">No startups are hiring right now. Open the <a href="{{ url_for('map_page') }}">map</a> to explore all startups.</td></tr>
  {% endfor %}
</table>
{% endblock %}
'''

ROUTES = '''# ---------- Hiring ----------

@app.get("/hiring")
def hiring_page():
    sector = request.args.get("sector", "")
    hiring = (Startup.status == "verified") & (Startup.is_hiring.is_(True))
    query = Startup.query.filter(hiring)
    if sector:
        query = query.filter(Startup.sector == sector)
    startups = query.order_by(Startup.name).all()
    sectors = [r[0] for r in db.session.query(Startup.sector).filter(hiring).distinct()
               .order_by(Startup.sector) if r[0]]
    return render_template("hiring.html", startups=startups, sector=sector, sectors=sectors)


@app.post("/dashboard/hiring/<int:startup_id>")
@role_required("startup")
def dashboard_hiring(startup_id):
    s = Startup.query.filter_by(id=startup_id, owner_id=current_user.id).first_or_404()
    s.is_hiring = bool(request.form.get("is_hiring"))
    roles = (request.form.get("hiring_roles") or "").strip()[:255]
    s.hiring_roles = roles or None
    db.session.commit()
    if s.is_hiring:
        flash(f"{s.name} is now shown as hiring.", "ok")
    else:
        flash(f"{s.name} is no longer shown as hiring.", "ok")
    return redirect(url_for("dashboard"))


'''

DASH_FORM = '''Live on the map{% endif %}</td>
      <td><form method="post" action="{{ url_for('dashboard_hiring', startup_id=s.id) }}" style="display:flex;gap:6px;align-items:center">
        <label style="white-space:nowrap"><input type="checkbox" name="is_hiring" value="1" {% if s.is_hiring %}checked{% endif %}> Hiring</label>
        <input name="hiring_roles" value="{{ s.hiring_roles or '' }}" placeholder="Roles, e.g. Backend engineer" maxlength="255">
        <button class="small">Save</button></form></td></tr>'''

# file -> (marker that shows it is already updated, list of edits)
# an edit is (old, new)  or  ("re", pattern, replacement)
PATCHES = {
    "app.py": ("is_hiring", [
        ('    status = db.Column(db.String(10), nullable=False, default="verified")  # verified | pending',
         '    status = db.Column(db.String(10), nullable=False, default="verified")  # verified | pending\n'
         '    is_hiring = db.Column(db.Boolean, nullable=False, default=False)\n'
         '    hiring_roles = db.Column(db.String(255))'),
        ('            "claimed": self.owner_id is not None,',
         '            "claimed": self.owner_id is not None,\n'
         '            "is_hiring": bool(self.is_hiring),\n'
         '            "hiring_roles": self.hiring_roles,'),
        ('("q", "sector", "funding_stage", "location")}', '("q", "sector", "funding_stage", "location", "hiring")}'),
        ('        query = query.filter(Startup.name.ilike(f"%{selected[\'q\']}%"))',
         '        query = query.filter(Startup.name.ilike(f"%{selected[\'q\']}%"))\n'
         '    if selected["hiring"]:\n'
         '        query = query.filter(Startup.is_hiring.is_(True))'),
        ('        popup = (f"<b>{safe(s.name)}</b>',
         '        hire = f"<br><b>Hiring:</b> {safe(s.hiring_roles or \'open roles\')}" if s.is_hiring else ""\n'
         '        popup = (f"<b>{safe(s.name)}</b>'),
        ('Cr{site}")', 'Cr{hire}{site}")'),
        ("# ---------- Command-line helpers ----------", ROUTES + "# ---------- Command-line helpers ----------"),
    ]),
    "schema.sql": ("is_hiring", [
        ("    status            ENUM('verified', 'pending') NOT NULL DEFAULT 'verified',",
         "    status            ENUM('verified', 'pending') NOT NULL DEFAULT 'verified',\n"
         "    is_hiring         BOOLEAN NOT NULL DEFAULT 0,\n"
         "    hiring_roles      VARCHAR(255),"),
    ]),
    "templates/base.html": ("hiring_page", [
        ("""<a href="{{ url_for('map_page') }}">Map</a>""",
         """<a href="{{ url_for('map_page') }}">Map</a>\n  <a href="{{ url_for('hiring_page') }}">Hiring</a>"""),
        ("</style>", "    .filters .check { display: flex; align-items: center; gap: 6px; padding: 0 6px; font-weight: 500; }\n  </style>"),
    ]),
    "templates/map.html": ('name="hiring"', [
        ('<button class="btn">Filter</button>',
         '<label class="check"><input type="checkbox" name="hiring" value="1" {% if selected.hiring %}checked{% endif %}> Hiring now</label>\n'
         '  <button class="btn">Filter</button>'),
        ("<th>Founded</th>", "<th>Founded</th><th>Hiring</th>"),
        ("<td>{{ s.founded_year }}</td>",
         '<td>{{ s.founded_year }}</td>\n    <td>{% if s.is_hiring %}<span class="badge" title="{{ s.hiring_roles or \'Open roles\' }}">Hiring</span>{% endif %}</td>'),
        ("re", r'colspan="(\d+)">No startups match', lambda m: 'colspan="%d">No startups match' % (int(m.group(1)) + 1)),
    ]),
    "templates/dashboard.html": ("dashboard_hiring", [
        ("<th>Status</th></tr>", "<th>Status</th><th>Hiring</th></tr>"),
        ("Live on the map{% endif %}</td></tr>", DASH_FORM),
        ("re", r'colspan="(\d+)">You haven', lambda m: 'colspan="%d">You haven' % (int(m.group(1)) + 1)),
    ]),
}


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)


def main():
    if not os.path.exists("app.py"):
        sys.exit("Run this from the startup_app folder (the one that contains app.py).")

    new_texts, problems = {}, []
    for path, (marker, edits) in PATCHES.items():
        if not os.path.exists(path):
            if path != "schema.sql":
                problems.append(f"{path}: file not found")
            continue
        text = read(path).replace("\r\n", "\n")
        if marker in text:
            print(f"  {path}: already updated, skipped")
            continue
        for edit in edits:
            if edit[0] == "re":
                text, n = re.subn(edit[1], edit[2], text, count=1)
                if n == 0:
                    problems.append(f"{path}: could not find a line matching {edit[1]!r}")
            else:
                old, new = edit
                if old not in text:
                    problems.append(f"{path}: could not find this text: {old[:70]!r}")
                else:
                    text = text.replace(old, new, 1)
        new_texts[path] = text

    # schema.sql is only a reference copy, so a mismatch there should not stop the rest
    if any(p.startswith("schema.sql") for p in problems):
        problems = [p for p in problems if not p.startswith("schema.sql")]
        new_texts.pop("schema.sql", None)
        print("  schema.sql: skipped (it looks different from the original, which is fine)")

    if problems:
        print("\nNothing was changed, because some lines were not found:")
        for p in problems:
            print("  -", p)
        sys.exit("Copy this message and send it to Claude.")

    for path, text in new_texts.items():
        if not os.path.exists(path + ".bak"):
            shutil.copy(path, path + ".bak")
        write(path, text)
        print(f"  {path}: updated (backup saved as {path}.bak)")
    if not os.path.exists("templates/hiring.html"):
        write("templates/hiring.html", HIRING_HTML)
        print("  templates/hiring.html: created")

    # ---- database ----
    sys.path.insert(0, os.getcwd())
    try:
        import app as appmod
        from sqlalchemy import inspect, text as sql
        with appmod.app.app_context():
            db = appmod.db
            have = {c["name"] for c in inspect(db.engine).get_columns("startups")}
            if "is_hiring" not in have:
                db.session.execute(sql("ALTER TABLE startups ADD COLUMN is_hiring BOOLEAN NOT NULL DEFAULT 0"))
            if "hiring_roles" not in have:
                db.session.execute(sql("ALTER TABLE startups ADD COLUMN hiring_roles VARCHAR(255) NULL"))
            db.session.commit()
            print("  database: columns is_hiring and hiring_roles are ready")

            answer = input("\nMark about 1 in 5 startups as hiring, with sample roles, so the page has demo data? (y/n): ")
            if answer.strip().lower().startswith("y"):
                result = db.session.execute(sql(
                    "UPDATE startups SET is_hiring = 1, hiring_roles = CASE sector "
                    "WHEN 'AI/ML' THEN 'ML engineer, Data analyst' "
                    "WHEN 'FinTech' THEN 'Backend engineer, Risk analyst' "
                    "WHEN 'HealthTech' THEN 'Full-stack developer, Clinical operations' "
                    "WHEN 'AgriTech' THEN 'Field operations lead, Data engineer' "
                    "ELSE 'Software engineer, Product designer' END "
                    "WHERE is_hiring = 0 AND status = 'verified' AND id % 5 = 0"))
                db.session.commit()
                print(f"  database: {result.rowcount} startups marked as hiring (sample data)")
    except Exception as err:  # most often: the DATABASE_URL setting is missing in this terminal
        print("\nThe files are updated, but the database step failed:")
        print("  ", str(err).splitlines()[0][:200])
        sys.exit("Set DATABASE_URL in this terminal (the $env: line), then run: python add_hiring.py again.")
    print("\nDone. Restart the server with: python app.py")


main()