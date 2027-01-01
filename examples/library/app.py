"""A fictional library, and its commands for the workshop. Its state is one file.

`python app.py install | version | reset | ask | state`: JSON comes in, JSON goes out.
"""
import asyncio
import json
import os
import sys
import tarfile
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
STATE = Path(os.environ.get("LOCAL_ASSISTANT_FOLDER", HERE)) / "library.json"
# In a machine, the SDK, the engine and the models are copied beside this file.
sys.path += map(str, HERE.glob("local_assistant-*.whl"))
ENGINE = HERE / "engine-program"


class Library:
    def __init__(self, data: dict[str, Any]) -> None:
        self.data = data

    def one(self, kind: str, id: str) -> dict[str, Any]:
        for own in self.data[kind]:
            if own["id"] == id:
                return own
        raise ValueError(f"{id} does not exist")

    def new(self, kind: str, **fields: Any) -> dict[str, Any]:
        taken = [int(own["id"].split("-")[1]) for own in self.data[kind]]
        own = {"id": f"{kind[0]}-{max(taken, default=0) + 1}", **fields}
        self.data[kind].append(own)
        return own

    def remove(self, kind: str, id: str) -> dict[str, Any]:
        own = self.one(kind, id)
        self.data[kind].remove(own)
        return own

    def free(self, book: dict[str, Any]) -> int:
        return book["copies"] - sum(loan["bookId"] == book["id"] for loan in self.data["loans"])

    def named(self, kind: str, member: str = "", book: str = "") -> list[dict[str, Any]]:
        return [
            own | {"book": self.one("books", own["bookId"])["title"], "member": self.one("members", own["memberId"])["name"]}
            for own in self.data[kind]
            if member in ("", own["memberId"]) and book in ("", own["bookId"])
        ]

    def list_books(self, query: str = "", available: bool = False) -> Any:
        books = [own | {"free": self.free(own)} for own in self.data["books"]]
        return [own for own in books if has(f"{own['title']} {own['author']}", query) and (own["free"] > 0 or not available)]

    def add_book(self, title: str, author: str, copies: int = 1) -> Any:
        return self.new("books", title=title, author=author, copies=copies)

    def update_copies(self, bookId: str, copies: int) -> Any:
        book = self.one("books", bookId)
        if copies < book["copies"] - self.free(book):
            raise ValueError("more copies are lent")
        book["copies"] = copies
        return book

    def delete_book(self, bookId: str) -> Any:
        if self.named("loans", book=bookId):
            raise ValueError("a copy is lent")
        return self.remove("books", bookId)

    def list_members(self, query: str = "") -> Any:
        return [own for own in self.data["members"] if has(f"{own['name']} {own['email']}", query)]

    def add_member(self, name: str, email: str) -> Any:
        return self.new("members", name=name, email=email, suspended=False)

    def update_email(self, memberId: str, email: str) -> Any:
        return change(self.one("members", memberId), email=email)

    def suspend_member(self, memberId: str, reason: str = "") -> Any:
        return change(self.one("members", memberId), suspended=True, reason=reason)

    def restore_member(self, memberId: str) -> Any:
        return change(self.one("members", memberId), suspended=False)

    def list_loans(self, memberId: str = "", bookId: str = "", late: bool = False) -> Any:
        return [own for own in self.named("loans", memberId, bookId) if own["daysLeft"] < 0 or not late]

    def lend_book(self, bookId: str, memberId: str, days: int = 21) -> Any:
        if self.one("members", memberId)["suspended"]:
            raise ValueError("this member is suspended")
        if self.free(self.one("books", bookId)) < 1:
            raise ValueError("no copy is free")
        return self.new("loans", bookId=bookId, memberId=memberId, daysLeft=days)

    def extend_loan(self, loanId: str, days: int) -> Any:
        loan = self.one("loans", loanId)
        return change(loan, daysLeft=loan["daysLeft"] + days)

    def return_book(self, loanId: str) -> Any:
        return self.remove("loans", loanId)

    def send_reminder(self, loanId: str, message: str = "") -> Any:
        self.data["reminders"].append({"loanId": self.one("loans", loanId)["id"], "message": message})
        return "sent"

    def reserve_book(self, bookId: str, memberId: str) -> Any:
        return self.new("reservations", bookId=self.one("books", bookId)["id"], memberId=self.one("members", memberId)["id"])

    def list_reservations(self, bookId: str = "", memberId: str = "") -> Any:
        return self.named("reservations", memberId, bookId)

    def cancel_reservation(self, reservationId: str) -> Any:
        return self.remove("reservations", reservationId)

    def read_statistics(self) -> Any:
        return {kind: len(self.data[kind]) for kind in ("books", "members", "loans", "reservations")}


def has(text: str, query: str) -> bool:
    return query.casefold() in text.casefold()


def change(own: dict[str, Any], **fields: Any) -> dict[str, Any]:
    own.update(fields)
    return own


def load() -> dict[str, Any]:
    return json.loads(STATE.read_text(encoding="utf-8"))


def save(data: dict[str, Any]) -> None:
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def reset(given: dict[str, Any]) -> None:
    data = json.loads((HERE / "data.json").read_text(encoding="utf-8"))
    save(data | {"reminders": [], "done": []} | (given.get("start") or {}))


def install() -> None:
    for archive in HERE.glob("local-assistant-*.tar.gz"):
        with tarfile.open(archive) as content:
            content.extractall(ENGINE, filter="data")


def settings(given: dict[str, Any]) -> dict[str, Any]:
    own = given["settings"] | {"language": given["language"]}
    if any(HERE.glob("*.gguf")):
        own["models"] = {"folder": str(HERE)} | own.get("models", {})
    return own


async def ask(given: dict[str, Any]) -> dict[str, Any]:
    from local_assistant import LocalAssistant, Text

    library, texts, answers = Library(load()), [], list(given["answers"])
    application = json.loads((HERE / "application.json").read_text(encoding="utf-8"))

    def run(action: str, values: dict[str, Any]) -> Any:
        if action not in {own["id"] for own in application["actions"]}:
            raise ValueError(f"{action} does not exist")
        result = getattr(library, action)(**values)
        # What was read is a fact too: a check can use it.
        library.data["done"].append({"action": action, "values": values})
        save(library.data)
        return result

    async def approve(_: Any) -> dict[str, Any] | None:
        return {} if given["approve"] else None

    async def reply(questions: list[Any]) -> list[list[str]]:
        return [[answers.pop(0) if answers else "I do not know"] for _ in questions]

    async with await LocalAssistant.start(
        program=os.environ.get("LOCAL_ASSISTANT") or next(ENGINE.rglob("local-assistant"), "local-assistant"),
        application=application,
        settings=settings(given),
        run=run,
        approve=approve,
        ask=reply,
        on_event=lambda event: texts.append(event.text) if isinstance(event, Text) else None,
    ) as assistant:
        await assistant.open()
        await assistant.ask(given["request"])
    return {"answer": "".join(texts).strip()}


def main() -> None:
    order, given = sys.argv[1], json.load(sys.stdin)
    if order == "version":
        result: Any = "1.0"
    elif order == "install":
        result = install()
    elif order == "reset":
        result = reset(given)
    elif order == "state":
        result = load()
    elif order == "ask":
        result = asyncio.run(ask(given))
    else:
        sys.exit(f"unknown order: {order}")
    json.dump(result, sys.stdout, ensure_ascii=False)


if __name__ == "__main__":
    main()
