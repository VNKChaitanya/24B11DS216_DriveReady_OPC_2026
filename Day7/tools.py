import csv, os
from dotenv import load_dotenv
from langchain_groq import ChatGroq

load_dotenv()                                   # reads GROQ_API_KEY from .env
llm = ChatGroq(model="openai/gpt-oss-20b", temperature=0.3, max_retries=3)

INVENTORY = {
    "gojo satoru nendoroid": 4500,
    "luffy gear 5 scale figure": 12000,
    "naruto ramen pop": 1500,
    "anya forger chibi": 2200,
    "zoro katana keychain": 450,
}

def save_order(order: dict, path: str = "data/orders.csv") -> None:
    """Append one approved order to the orders file."""
    os.makedirs("data", exist_ok=True)
    is_new = not os.path.exists(path)
    with open(path, "a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["name", "item", "qty", "date", "hologram_verified", "total"])
        if is_new:
            writer.writeheader()
        writer.writerow(order)