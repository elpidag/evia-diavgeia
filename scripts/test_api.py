"""Round-trip smoke test against the running uvicorn server."""
from __future__ import annotations

import json
import sys
import urllib.parse
import urllib.request

BASE = "http://127.0.0.1:8000"
ADA = "6ΜΝΨ4653Π8-Γ5Ν"


def post(path: str, fields: dict[str, str]) -> tuple[int, str]:
    url = BASE + path
    data = urllib.parse.urlencode(fields).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        method="POST",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    try:
        with urllib.request.urlopen(req) as resp:
            return resp.status, resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", errors="replace")


def main() -> int:
    encoded_ada = urllib.parse.quote(ADA, safe="")
    print(f"ADA          : {ADA}")
    print(f"encoded path : /annotations/{encoded_ada}")

    print("\n--- POST valid annotation ---")
    code, body = post(
        f"/annotations/{encoded_ada}",
        {"category": "Antinero", "relevance": "high", "type_of_act": "anathesi", "notes": "test note"},
    )
    print(f"status: {code}")
    print(f"body: {body[:200]}")
    assert code == 200, f"expected 200, got {code}"

    print("\n--- POST bad enum -> expect 422 ---")
    code, body = post(f"/annotations/{encoded_ada}", {"category": "Bogus"})
    print(f"status: {code}")
    assert code == 422, f"expected 422, got {code}"

    print("\n--- POST unknown ADA -> expect 404 ---")
    code, body = post("/annotations/DOES-NOT-EXIST", {"category": "Other"})
    print(f"status: {code}")
    assert code == 404, f"expected 404, got {code}"

    print("\n--- GET / and re-fetch the saved card to confirm dropdowns are pre-selected ---")
    with urllib.request.urlopen(BASE + "/?q=" + urllib.parse.quote("ρητινεργατών")) as resp:
        html = resp.read().decode("utf-8")
    idx = html.find(f"id=\"card-{ADA}\"")
    assert idx >= 0, "card not found in HTML — search filter changed?"
    # back up to the opening <article so data-saved="…" attribute is included
    art_start = html.rfind("<article", 0, idx)
    # Each card spans ~8 KB once rendered (lots of <option>s in the type filter)
    art_end = html.find("</article>", idx)
    card_html = html[art_start : art_end + len("</article>")]
    for token in [
        'value="Antinero" selected',
        'value="high" selected',
        'value="anathesi" selected',
        '✓ saved',
        'data-saved="true"',
        'test note',
    ]:
        ok = token in card_html
        print(f"  {'OK' if ok else 'MISS'}  {token}")
        assert ok, f"missing token: {token}"

    print("\n--- GET /export.csv ---")
    with urllib.request.urlopen(BASE + "/export.csv") as resp:
        assert resp.status == 200
        body = resp.read().decode("utf-8-sig")
    lines = body.splitlines()
    print(f"  rows (header + data): {len(lines)}")
    print(f"  header: {lines[0]}")
    print(f"  first row: {lines[1][:120]}")
    print(f"  contains our ADA: {ADA in body}")
    print(f"  contains 'Antinero': {'Antinero' in body}")

    print("\nALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
