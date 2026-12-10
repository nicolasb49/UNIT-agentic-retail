"""Modellgespräch und gemeinsame Prüfung von Shop-Plänen."""

import json
from dataclasses import dataclass, field
from decimal import ROUND_CEILING, Decimal

from .model import ModelResponseError
from .retail import validate_item


@dataclass
class Plan:
    reply: str
    action: str = "ask"
    items: list = field(default_factory=list)
    explanation: list = field(default_factory=list)
    session_updates: dict = field(default_factory=dict)


def request_plan(shop, state, message, model, prompt, interpret=None):
    context = f"{prompt}\nAktueller Warenkorb: {json.dumps(state['cart'])}"
    messages = [{"role": "system", "content": context}]
    messages.extend({"role": entry["role"], "content": entry["content"]} for entry in state["messages"][-20:])
    messages.append({"role": "user", "content": message})

    for attempt in range(2):
        result = model.complete(messages)
        try:
            data = json.loads(result["choices"][0]["message"]["content"])
            reply, action = data["reply"], data["action"]
            if not isinstance(reply, str) or not reply.strip() or action not in ("ask", "cart"):
                raise ValueError("Antwort oder Aktion ungültig")
            plan = Plan(reply.strip(), action)
            if interpret is not None:
                return interpret(plan, data)
            return validate_plan(shop, plan, data)
        except (KeyError, TypeError, ValueError, IndexError, AttributeError) as exc:
            if attempt:
                raise ModelResponseError(
                    "UNIT hat keinen gültigen Projektplan geliefert. Bitte erneut versuchen."
                ) from exc
            messages.append(
                {
                    "role": "user",
                    "content": "Formatiere die Entscheidung erneut exakt im vorgegebenen JSON-Schema mit gültigen Artikel-IDs und Mengen.",
                }
            )


def validate_plan(shop, plan, data):
    reason = data.get("reason")
    if not isinstance(reason, str) or not reason.strip():
        raise ValueError("Begründung fehlt")
    plan.explanation.append(reason.strip())
    if plan.action == "cart":
        _apply_cart_plan(shop, plan, data)
    return plan


def _apply_cart_plan(shop, plan, data):
    rows = data["items"]
    if not isinstance(rows, list):
        raise TypeError("Warenkorbpositionen müssen eine Liste sein")
    seen = set()
    for row in rows:
        sku, quantity, need = row["id"], row["qty"], row.get("need")
        if sku in seen:
            raise ValueError("Artikel mehrfach im Warenkorb")
        if sku in shop.coverage and need is not None:
            quantity, explanation = _calculate_packs(shop, sku, need)
            plan.explanation.append(explanation)
        validate_item(shop, sku, quantity)
        seen.add(sku)
        plan.items.append({"id": sku, "qty": quantity})

    budget = data.get("budget_eur")
    if type(budget) in (int, float) and 0 <= budget <= 100000000:
        total = sum(shop.by_id[item["id"]]["price"] * item["qty"] for item in plan.items)
        delta = total - round(budget * 100)
        if delta > 0:
            plan.explanation.insert(
                0,
                f"Über deinem Budget von {budget:g} €: Der Vorschlag kostet {delta // 100},{delta % 100:02d} € mehr.",
            )


def _calculate_packs(shop, sku, need):
    if type(need) not in (int, float) or not 0 < need <= 1000000:
        raise ValueError("Bedarf muss eine positive Zahl bis 1000000 sein")
    size, unit = shop.coverage[sku]
    amount = Decimal(str(need))
    packs = amount / Decimal(str(size))
    quantity = int(packs.to_integral_value(rounding=ROUND_CEILING))
    amount_de = str(amount).replace(".", ",")
    size_de = str(size).replace(".", ",")
    return (
        quantity,
        f"{shop.by_id[sku]['name']}: {amount_de} {unit} Bedarf bei {size_de} {unit} pro Einheit → {quantity} Stück.",
    )
