"""Download the public files once, one at a time, into data/. About 60 MB. Stops at the first refusal. usage: fetch.py"""
import time
import urllib.error
import urllib.request
from pathlib import Path

DATA = Path(__file__).parent.parent / "data"
RUNS = "https://raw.githubusercontent.com/HuanzhiMao/BFCL-Result/main/2025-03-17"
QUESTIONS = "https://huggingface.co/datasets/gorilla-llm/Berkeley-Function-Calling-Leaderboard/resolve/main"
GROUPS = ["simple", "multiple", "live_simple", "live_multiple", "irrelevance"]
# open models, used to design and fit
DESIGN = ["Qwen_Qwen2.5-1.5B-Instruct-FC", "Qwen_Qwen2.5-7B-Instruct-FC", "Qwen_Qwen2.5-14B-Instruct-FC", "NousResearch_Hermes-2-Pro-Llama-3-8B",
          "NousResearch_Hermes-2-Pro-Mistral-7B", "open-mistral-nemo-2407-FC", "DeepSeek-V3-FC", "meetkai_functionary-small-v3.1-FC"]
# only scored at the end, never used to fit
FINAL = ["gpt-4o-2024-11-20-FC", "gpt-4o-mini-2024-07-18-FC", "claude-3-5-haiku-20241022-FC", "gemini-2.0-flash-001-FC", "command-r7b-12-2024-FC",
         "meta-llama_Llama-3.1-70B-Instruct-FC", "open-mixtral-8x22b-FC", "tiiuae_Falcon3-7B-Instruct-FC"]


def main():
    jobs = [(f"{QUESTIONS}/BFCL_v3_{g}.json", f"questions/{g}.json") for g in GROUPS]
    jobs += [(f"{RUNS}/{k}/{m}/BFCL_v3_{g}_{k}.json", f"{k}/{m}/{g}.json") for m in DESIGN + FINAL for g in GROUPS for k in ("result", "score")]
    for url, to in jobs:
        path = DATA / to
        if path.exists():
            continue
        try:
            body = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "callguard-study/0.1"}), timeout=60).read()
        except urllib.error.HTTPError as e:
            raise SystemExit(f"stopped: {e.code} for {url}")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
        time.sleep(0.2)
    print("files", sum(1 for _ in DATA.rglob("*.json")))


if __name__ == "__main__":
    main()
