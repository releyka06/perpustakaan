from __future__ import annotations

from flask import Flask, request, jsonify, render_template_string
from Perpustakaan import load_books, forward_chaining_recommend, explain_input_summary

app = Flask(__name__)

DATA_PATH = "Pustaka.json"


HTML_PAGE = """
<!doctype html>
<html lang="id">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Expert System Perpustakaan</title>
  <style>
    body { font-family: Arial, sans-serif; max-width: 980px; margin: 24px auto; padding: 0 16px; }
    .card { border: 1px solid #ddd; border-radius: 12px; padding: 16px; margin: 12px 0; }
    .muted { color: #666; }
    label { display:block; margin-top: 10px; }
    input, select { width: 100%; padding: 10px; border-radius: 10px; border: 1px solid #ccc; }
    button { margin-top: 12px; padding: 10px 14px; border-radius: 10px; border: 0; cursor: pointer; }
    ul { margin-top: 8px; }
    .row { display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 12px; }
    @media (max-width: 720px) { .row { grid-template-columns: 1fr; } }
    .badge { display:inline-block; padding: 2px 10px; border: 1px solid #ddd; border-radius: 999px; margin-right: 6px; }
  </style>
</head>
<body>
  <h1>Expert System Perpustakaan</h1>
  <p class="muted">Rekomendasi buku dengan inferensi <b>Forward Chaining</b> + <b>Explanation Facility</b>.</p>

  <div class="card">
    <form method="post" action="/recommend">
      <div class="row">
        <div>
          <label>Budget maksimum (Rp)</label>
          <input name="max_price" type="number" min="0" placeholder="contoh: 100000" value="{{ max_price or '' }}">
        </div>
        <div>
          <label>Konten</label>
          <select name="content">
            <option value="" {% if not content %}selected{% endif %}>(bebas)</option>
            <option value="fiksi" {% if content=='fiksi' %}selected{% endif %}>Fiksi</option>
            <option value="nonfiksi" {% if content=='nonfiksi' %}selected{% endif %}>Non Fiksi</option>
          </select>
        </div>
        <div>
          <label>Penulis</label>
          <input name="author" type="text" placeholder="contoh: Tere Liye" value="{{ author or '' }}">
        </div>
      </div>
      <button type="submit">Rekomendasikan</button>
    </form>
  </div>

  {% if ran %}
    <div class="card">
      <h2>Fakta Input</h2>
      <ul>
        {% for s in input_summary %}
          <li>{{ s }}</li>
        {% endfor %}
      </ul>
    </div>

    <h2>Hasil Rekomendasi</h2>
    {% if recs|length == 0 %}
      <p class="muted">Tidak ada rekomendasi yang cocok. Coba isi minimal salah satu kriteria (budget/konten/penulis).</p>
    {% else %}
      {% for r in recs %}
        <div class="card">
          <h3>{{ loop.index }}. {{ r.book.judul }}</h3>
          <div class="muted">
            <span class="badge">Penulis: {{ r.book.penulis }}</span>
            <span class="badge">Konten: {{ r.book.konten }}</span>
            <span class="badge">Harga: Rp {{ "{:,}".format(r.book.harga) }}</span>
            <span class="badge">Skor: {{ r.score }}</span>
          </div>

          {% if r.book.tag %}
            <p class="muted">Tag: {{ ", ".join(r.book.tag) }}</p>
          {% endif %}

          <h4>Explanation Facility (Alasan)</h4>
          <ul>
            {% for reason in r.reasons %}
              <li>{{ reason }}</li>
            {% endfor %}
          </ul>
        </div>
      {% endfor %}
    {% endif %}
  {% endif %}
</body>
</html>
"""


@app.get("/")
def index():
    return render_template_string(
        HTML_PAGE,
        ran=False,
        recs=[],
        author="",
        content="",
        max_price="",
        input_summary=[],
    )


@app.post("/recommend")
def recommend_form():
    books = load_books(DATA_PATH)

    author = (request.form.get("author") or "").strip()
    content = (request.form.get("content") or "").strip().lower()
    max_price_raw = (request.form.get("max_price") or "").strip()

    facts = {}
    if author:
        facts["author"] = author
    if content in ("fiksi", "nonfiksi"):
        facts["content"] = content
    if max_price_raw != "":
        try:
            facts["max_price"] = int(max_price_raw)
        except ValueError:
            facts["max_price"] = None  # invalid input -> ignored by rules

    wm = forward_chaining_recommend(books, facts)
    recs = wm.as_sorted_list()

    return render_template_string(
        HTML_PAGE,
        ran=True,
        recs=recs,
        author=author,
        content=content if content in ("fiksi", "nonfiksi") else "",
        max_price=max_price_raw,
        input_summary=explain_input_summary(facts),
    )


@app.post("/api/recommend")
def api_recommend():
    """
    JSON API:
    POST /api/recommend
    body: {"max_price": 100000, "content":"fiksi", "author":"Tere"}
    """
    payload = request.get_json(silent=True) or {}

    books = load_books(DATA_PATH)
    facts = {}

    author = (payload.get("author") or "").strip()
    content = (payload.get("content") or "").strip().lower()
    max_price = payload.get("max_price")

    if author:
        facts["author"] = author
    if content in ("fiksi", "nonfiksi"):
        facts["content"] = content
    if max_price is not None and str(max_price).strip() != "":
        try:
            facts["max_price"] = int(max_price)
        except (TypeError, ValueError):
            pass

    wm = forward_chaining_recommend(books, facts)
    recs = wm.as_sorted_list()

    return jsonify(
        {
            "facts": facts,
            "recommendations": [
                {
                    "id": r.book.id,
                    "judul": r.book.judul,
                    "penulis": r.book.penulis,
                    "harga": r.book.harga,
                    "konten": r.book.konten,
                    "tag": r.book.tag,
                    "score": r.score,
                    "reasons": r.reasons,
                }
                for r in recs
            ],
        }
    )


if __name__ == "__main__":
    # Jalankan: python app.py
    app.run(host="0.0.0.0", port=5000, debug=True)
 