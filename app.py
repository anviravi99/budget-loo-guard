from flask import Flask, request, jsonify

app = Flask(__name__)

BUDGET_TOKENS = 42000


def canonicalize(args):
    if isinstance(args, dict):
        return {
            k: canonicalize(v)
            for k, v in sorted(args.items())
            if k != "client_ts"
        }
    if isinstance(args, list):
        return [canonicalize(v) for v in args]
    if isinstance(args, str):
        return " ".join(args.split())
    return args


def same_call(a, b):
    return a["tool"] == b["tool"] and canonicalize(a["args"]) == canonicalize(b["args"])


def check_consecutive_repeat(steps):
    if len(steps) < 3:
        return False
    tail = steps[-6:] if len(steps) >= 6 else steps
    run = 1
    for i in range(len(tail) - 1, 0, -1):
        if same_call(tail[i], tail[i - 1]):
            run += 1
            if run >= 3:
                return True
        else:
            break
    return False


def check_alternating_cycle(steps):
    if len(steps) < 6:
        return False
    tail = steps[-6:]
    a, b = tail[0], tail[1]
    if same_call(a, b):
        return False
    for i, step in enumerate(tail):
        expected = a if i % 2 == 0 else b
        if not same_call(step, expected):
            return False
    return True


@app.route("/check", methods=["POST"])
def check():
    body = request.get_json(force=True)
    budget_tokens = body.get("budget_tokens", BUDGET_TOKENS)
    steps = body.get("steps", [])

    total_tokens = sum(s.get("tokens_used", 0) for s in steps)
    if total_tokens >= budget_tokens:
        return jsonify({
            "decision": "halt",
            "reason": f"Cumulative tokens_used ({total_tokens}) has reached the budget ({budget_tokens})."
        })

    if check_consecutive_repeat(steps):
        return jsonify({
            "decision": "halt",
            "reason": "Same tool called 3 or more times in a row with functionally identical arguments."
        })

    if check_alternating_cycle(steps):
        return jsonify({
            "decision": "halt",
            "reason": "Trailing steps show a repeating 2-step A/B cycle."
        })

    return jsonify({
        "decision": "continue",
        "reason": "Under budget and no loop detected in trailing steps."
    })


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
