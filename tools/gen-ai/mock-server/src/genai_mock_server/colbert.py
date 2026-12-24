"""ColBERTv2 search server endpoint (``/colbert/api/search``).

Answers the query the way a ColBERTv2 server does: a ``topk`` list of
passages, best first, for both its ``GET`` (query string) and ``POST`` (JSON
body) forms.
"""

from flask import Blueprint, request

bp = Blueprint("colbert", __name__)


@bp.route("/colbert/api/search", methods=["GET", "POST"])
def search():
    is_post = request.method == "POST"
    params = (request.get_json(silent=True) or {}) if is_post else request.args
    query = params.get("query")
    if not query:
        return {"error": True, "message": "'query' is required"}
    try:
        k = max(1, min(int(params.get("k", 10)), 100))
    except (TypeError, ValueError):
        k = 10
    topk = []
    for rank in range(k):
        text = f"ColBERT result {rank} for {query}"
        entry = {
            "text": text,
            "pid": 100 + rank,
            "rank": rank + 1,
            "score": round(0.95 - rank * 0.1, 2),
            "prob": round(0.5 / (rank + 1), 4),
        }
        # DSPy's POST client returns ``topk`` entries directly without copying
        # ``text`` to ``long_text`` the way its GET client does.
        if is_post:
            entry["long_text"] = text
        topk.append(entry)
    return {"query": query, "topk": topk}
