"""Локальный интерфейс мастера. Запуск: python app.py."""
import asyncio
import re

import uvicorn
from starlette.applications import Starlette
from starlette.responses import FileResponse, JSONResponse
from starlette.routing import Route
from starlette.middleware.trustedhost import TrustedHostMiddleware

from agent import ROOT, Run
from demo import CASES

runs = {}
tasks = set()


async def home(request):
    return FileResponse(ROOT / "index.html")


async def samples(request):
    return JSONResponse(CASES)


def local(request):
    return (request.headers.get("origin") == str(request.base_url).rstrip("/")
            and request.headers.get("content-type") == "application/json")


async def confirm(run):
    run.vote = asyncio.get_running_loop().create_future()
    try:
        return await asyncio.wait_for(run.vote, 300)
    except TimeoutError:
        run.event("Время подтверждения истекло")
        return False


async def start(request):
    if not local(request):
        return JSONResponse({}, 403)
    task = (await request.json()).get("task")
    if not isinstance(task, str) or not 1 <= len(task.strip()) <= 1500:
        return JSONResponse({}, 400)
    if len(tasks) >= 4:
        return JSONResponse({}, 429)
    run = Run(task)
    runs[run.id] = run
    if len(runs) > 100:
        for key in list(runs):
            if runs[key].done:
                del runs[key]
                break
    job = asyncio.create_task(run.execute(confirm))
    tasks.add(job)
    job.add_done_callback(tasks.discard)
    return JSONResponse({"id": run.id})


async def state(request):
    run = runs.get(request.path_params["key"])
    if not run:
        return JSONResponse({}, 404)
    if request.method == "POST":
        if not local(request):
            return JSONResponse({}, 403)
        vote = (await request.json()).get("approved")
        if not run.pending or run.vote.done() or type(vote) is not bool:
            return JSONResponse({}, 409)
        run.vote.set_result(vote)
    return JSONResponse(dict(done=run.done, steps=run.steps, draft=run.pending,
                             tokens=run.tokens, conflict=run.conflict, ticket=run.ticket,
                             reason=run.reason, sheet=run.sheet() if run.done else ""))


async def download(request):
    key, name = request.path_params["key"], request.path_params["name"]
    if re.fullmatch("[0-9a-f]{32}", key) and name in {
            "shift.md", "trace.json", "ticket.json", "refusal.json"}:
        file = ROOT / "outbox" / key / name
        if file.is_file():
            return FileResponse(file, filename=name)
    return JSONResponse({}, 404)


app = Starlette(routes=[
    Route("/", home), Route("/cases", samples), Route("/runs", start, methods=["POST"]),
    Route("/runs/{key}", state, methods=["GET", "POST"]), Route("/files/{key}/{name}", download)])
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8088)
