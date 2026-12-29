"""Offline design example. No credentials, network, shell or authority to execute.
Prices are conservative per-machine totals supplied by the test fixture.
"""
def recommend(plan):
    def valid(n, minimum=1):
        return type(n) is int and n >= minimum
    if plan.get("simulation") is not True:
        raise ValueError("Demo records only")
    if not all(valid(plan.get(k)) for k in ("machines", "gpus_per_machine", "budget_micro_usd", "deadline_min")):
        raise ValueError("Positive integral constraints required")
    count = plan["machines"]
    results = []
    for o in plan["offers"]:
        if type(o.get("spot")) is not bool:
            continue
        if o["spot"] and not (plan.get("allow_interrupt") is True and plan.get("resumable") is True):
            continue
        if not (valid(o.get("per_machine_upper_micro_usd")) and valid(o.get("wait_max_min"), 0) and valid(o.get("runtime_min"))):
            continue
        cost = count * o["per_machine_upper_micro_usd"]
        if cost <= plan["budget_micro_usd"] and o["wait_max_min"] + o["runtime_min"] <= plan["deadline_min"]:
            results.append((cost, o["id"]))
    return {"preview_only":True, "gpu_count_per_machine":plan["gpus_per_machine"],
            "total_gpus":count*plan["gpus_per_machine"], "options":sorted(results)}
