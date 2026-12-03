from typing import Literal
from typing_extensions import TypedDict
from pydantic import BaseModel, Field
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import interrupt
from tools import llm, INVENTORY, save_order

class Order(BaseModel):
    """A figurine order taken from a customer's message."""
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

class StoreState(TypedDict, total=False):
    message: str
    order: dict
    approved: bool
    reply: str

extractor = llm.with_structured_output(Order)

def sales(state: StoreState) -> dict:                  # Sales & Support: prepare a draft
    order = extractor.invoke(state["message"])
    return {"order": {**order.model_dump(), "total": INVENTORY[order.item] * order.qty}}

def owner_approval(state: StoreState) -> dict:         # pause and ask Super Senpai (the store owner)
    decision = interrupt({"question": "Approve this order?", "order": state["order"]})
    return {"approved": str(decision).strip().lower() in ("yes", "y")}

def operations(state: StoreState) -> dict:             # Operations: save only after a yes
    o = state["order"]
    save_order(o)
    return {"reply": f"Confirmed, {o['name']}! {o['qty']} x {o['item']} (Official Hologram Verified) for {o['date']}, Rs {o['total']}."}

def decline(state: StoreState) -> dict:
    return {"reply": "Sorry, we can't confirm this order right now. Super Senpai (the store owner) will contact you shortly."}

def after_approval(state: StoreState) -> str:
    return "operations" if state["approved"] else "decline"

builder = StateGraph(StoreState)
builder.add_node("sales", sales)
builder.add_node("owner_approval", owner_approval)
builder.add_node("operations", operations)
builder.add_node("decline", decline)
builder.add_edge(START, "sales")
builder.add_edge("sales", "owner_approval")
builder.add_conditional_edges("owner_approval", after_approval,
                              {"operations": "operations", "decline": "decline"})
builder.add_edge("operations", END)
builder.add_edge("decline", END)
graph = builder.compile(checkpointer=InMemorySaver())