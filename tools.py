"""The functions the model is allowed to call, plus their descriptions."""

import db

# ------------------------------------------------------------ functions ---


def get_ticket_price(destination_city: str) -> str:
    print(f"TOOL CALLED: get_ticket_price({destination_city})", flush=True)
    price = db.get_price(destination_city)
    if price is None:
        return f"No price data available for {destination_city}."
    return f"The price of a return ticket to {destination_city} is ${price:.2f}."


def set_ticket_price(destination_city: str, price: float) -> str:
    print(f"TOOL CALLED: set_ticket_price({destination_city}, {price})", flush=True)
    try:
        price = float(price)
    except (TypeError, ValueError):
        return f"'{price}' is not a valid price."
    if price < 0:
        return "Price cannot be negative."
    db.set_price(destination_city, price)
    return f"The price of a return ticket to {destination_city} is now ${price:.2f}."


# -------------------------------------------------------------- schemas ---

price_function = {
    "name": "get_ticket_price",
    "description": "Get the price of a return ticket to the destination city. "
    "Call this whenever you need to know the ticket price, for example when a "
    "customer asks 'How much is a ticket to this city'.",
    "parameters": {
        "type": "object",
        "properties": {
            "destination_city": {
                "type": "string",
                "description": "The city that the customer wants to travel to",
            }
        },
        "required": ["destination_city"],
        "additionalProperties": False,
    },
}

set_price_function = {
    "name": "set_ticket_price",
    "description": "Create or update the price of a return ticket to a destination "
    "city. Call this when a staff member asks to set, change or update a price.",
    "parameters": {
        "type": "object",
        "properties": {
            "destination_city": {
                "type": "string",
                "description": "The city whose ticket price should be set",
            },
            "price": {
                "type": "number",
                "description": "The new return ticket price in US dollars",
            },
        },
        "required": ["destination_city", "price"],
        "additionalProperties": False,
    },
}

TOOLS = [
    {"type": "function", "function": price_function},
    {"type": "function", "function": set_price_function},
]

# name -> python function, used to dispatch a tool call
TOOL_REGISTRY = {
    "get_ticket_price": get_ticket_price,
    "set_ticket_price": set_ticket_price,
}
