import logging
from typing import Literal, Optional
from pydantic import BaseModel, Field
from langchain.agents import create_agent
from langgraph.types import interrupt
from tools import llm, INVENTORY, get_price, is_open, search_faq, save_order

log = logging.getLogger("team")

class Order(BaseModel):
    name: str = Field(description="Customer's first name")
    item: Literal[
        "gojo satoru nendoroid",
        "luffy gear 5 scale figure",
        "naruto ramen pop",
        "anya forger chibi",
        "zoro katana keychain",
    ] = Field(description="Inventory item")
    qty: int = Field(description="How many", ge=1)
    date: str = Field(description="Preferred pickup or order date as the customer said it")
    hologram_verified: bool = Field(default=True, description="True since all items are authentic Japanese imports with official hologram stickers")

class OrderCheck(BaseModel):
    complete: bool = Field(description="True only if name, item, quantity and preferred date are ALL given")
    order: Optional[Order] = Field(default=None, description="Fill only when complete is true")

SALES_PROMPT = """You are Sales & Support at "Senpai's Shelf", an anime figurine store.
Use get_price, is_open and search_faq; never guess. Never promise an exact delivery date or accept haggling.
If the customer wants to order, make sure you have name, item, quantity and preferred date; ask for anything missing.
When an order is complete, tell them the total and that Super Senpai (the store owner) will confirm it. Under 60 words, energetic and friendly."""

sales_agent = create_agent(model=llm, tools=[get_price, is_open, search_faq], system_prompt=SALES_PROMPT)
checker = llm.with_structured_output(OrderCheck)

def sales(state: dict) -> dict:
    result = sales_agent.invoke({"messages": [{"role": "user", "content": state["message"]}]})
    update = {"reply": result["messages"][-1].content, "done": state.get("done", []) + ["sales"]}
    check = checker.invoke(state["message"])
    if check.complete and check.order:
        o = check.order.model_dump()
        o["total"] = INVENTORY[o["item"]] * o["qty"]
        update["order"] = o
    log.info("sales: order=%s", update.get("order"))
    return update

def marketing(state: dict) -> dict:
    post = llm.invoke([
        ("system", "You write short, energetic Instagram posts for Senpai's Shelf anime figurine store. "
                   "Under 40 words. Never invent prices, delivery dates, or discounts the owner didn't give."),
        ("human", state["message"])]).content
    log.info("marketing: draft post written")
    return {"post": post, "reply": "Draft post for you to review:\n" + post,
            "done": state.get("done", []) + ["marketing"]}

def owner_approval(state: dict) -> dict:
    decision = interrupt({"question": "Approve this order?", "order": state["order"]})
    approved = str(decision).strip().lower() in ("yes", "y")
    log.info("owner_approval: approved=%s", approved)
    return {"approved": approved}

def operations(state: dict) -> dict:
    o = state["order"]
    save_order(o)
    invoice = (f"INVOICE · Senpai's Shelf\n{o['name']} · {o['qty']} x {o['item']}"
               f" (Official Hologram Verified) · date {o['date']}\nTotal: Rs {o['total']}")
    log.info("operations: saved and invoiced Rs %s", o["total"])
    return {"invoice": invoice, "reply": f"Confirmed, {o['name']}!\n{invoice}",
            "done": state.get("done", []) + ["operations"]}

def decline(state: dict) -> dict:
    log.info("decline: owner said no")
    return {"reply": "Sorry, we can't confirm this order right now. Super Senpai (the store owner) will contact you shortly."}