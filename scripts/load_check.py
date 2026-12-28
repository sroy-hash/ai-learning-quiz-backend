"""Load check from the DevOps guide: 20 learners at once, 3 uploads, 95% of the requests under 300 ms.

    python -m scripts.load_check http://127.0.0.1:8099/api/v1

Run it against the demo data only (scripts/demo_data.py): it creates 20 learner accounts and uploads
3 small files. AI answers are not part of the 300 ms target and are not measured.
"""

import asyncio
import random
import sys
import time
from uuid import uuid4

import httpx

PASSWORD = "Demo-Password-1"
LEARNERS = 20
SECONDS = 40


async def login(client: httpx.AsyncClient, email: str) -> dict[str, str]:
    answer = await client.post("/auth/login", json={"email": email, "password": PASSWORD})
    answer.raise_for_status()
    return {"Authorization": f"Bearer {answer.json()['access_token']}"}


async def new_learner(client: httpx.AsyncClient, admin: dict[str, str]) -> dict[str, str]:
    email = f"load-{uuid4().hex[:10]}@example.com"
    invite = await client.post("/invitations", json={"email": email, "role": "learner"}, headers=admin)
    invite.raise_for_status()
    body = {"token": invite.json()["invite_token"], "name": "Load Learner", "password": PASSWORD}
    answer = await client.post("/auth/accept-invite", json=body)
    answer.raise_for_status()
    return {"Authorization": f"Bearer {answer.json()['access_token']}"}


async def main(api: str) -> None:
    times: dict[str, list[float]] = {}
    errors: list[str] = []
    async with httpx.AsyncClient(base_url=api, timeout=30) as client:
        admin, trainer = await login(client, "admin@example.com"), await login(client, "trainer@example.com")
        course = (await client.get("/courses", headers=trainer)).json()["items"][0]["id"]
        learners = [await new_learner(client, admin) for _ in range(LEARNERS)]
        (await client.post(f"/courses/{course}/enrollments", json={"all_learners": True}, headers=trainer))

        async def timed(name: str, method: str, path: str, who: dict[str, str], **kwargs) -> None:
            started = time.perf_counter()
            answer = await client.request(method, path, headers=who, **kwargs)
            times.setdefault(name, []).append((time.perf_counter() - started) * 1000)
            if answer.is_error:
                errors.append(f"{name}: {answer.status_code}")

        end = time.monotonic() + SECONDS

        async def learner(who: dict[str, str]) -> None:
            pages = [
                ("workspace", "/workspace"), ("courses", "/courses"), ("quizzes", f"/courses/{course}/quizzes"),
                ("progress", "/me/progress"), ("assignments", f"/courses/{course}/assignments"),
            ]
            while time.monotonic() < end:
                await timed(*(lambda p: (p[0], "GET", p[1]))(random.choice(pages)), who)
                await asyncio.sleep(random.uniform(0.8, 1.6))  # a quick reader, inside the 60 requests a minute

        async def uploader(number: int) -> None:
            await asyncio.sleep(number * 5)
            text = f"# Load check {uuid4().hex}\n\n" + "A chunk holds at most 800 tokens in this course. " * 200
            file = {"file": (f"load-{number}.md", text.encode(), "text/markdown")}
            await timed("upload", "POST", f"/courses/{course}/documents", trainer, files=file)

        await asyncio.gather(*(learner(w) for w in learners), *(uploader(n) for n in range(3)))

    everything = sorted(t for values in times.values() for t in values)
    p95 = everything[int(len(everything) * 0.95)]
    print(f"{'request':12} {'count':>6} {'median ms':>10} {'p95 ms':>8} {'max ms':>8}")
    for name, values in sorted(times.items()):
        values.sort()
        middle, high = values[len(values) // 2], values[int(len(values) * 0.95)]
        print(f"{name:12} {len(values):6} {middle:10.0f} {high:8.0f} {values[-1]:8.0f}")
    print(f"\n{len(everything)} requests by {LEARNERS} learners in {SECONDS} s, {len(errors)} errors {errors[:3]}")
    print(f"95% under {p95:.0f} ms: {'PASS' if p95 < 300 and not errors else 'FAIL'} (target 300 ms)")
    raise SystemExit(0 if p95 < 300 and not errors else 1)


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000/api/v1"))
