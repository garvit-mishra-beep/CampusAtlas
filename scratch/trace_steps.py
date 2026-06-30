import json

def trace():
    log_path = r"C:\Users\garvi\.gemini\antigravity-ide\brain\0123b57d-e8fb-4bac-8d97-57f4024dd40c\.system_generated\logs\transcript.jsonl"
    with open(log_path, "r", encoding="utf-8") as f:
        for line in f:
            try:
                data = json.loads(line)
                step = data.get("step_index")
                if step is not None and 300 <= step <= 310:
                    if data.get("type") in ["USER_INPUT", "SYSTEM_MESSAGE"] or data.get("source") in ["USER_EXPLICIT", "SYSTEM"]:
                        print(f"Step {step} | Source: {data.get('source')} | Type: {data.get('type')}")
                        print(f"  Content: {data.get('content')[:500]}")
            except Exception as e:
                pass

if __name__ == "__main__":
    trace()
