import requests
import time
import random

def generate_load(n=200):
    prompts = [
        "What is observability?",
        "Explain Prometheus.",
        "How to use Grafana?",
        "What are SLOs?",
        "Explain model drift.",
        "How to monitor LLMs?",
        "What is tail sampling?",
        "Explain distributed tracing.",
        "What is OpenTelemetry?",
        "How to use Loki?"
    ]
    
    print(f"Starting to generate {n} requests...")
    for i in range(n):
        prompt = random.choice(prompts)
        fail = random.random() < 0.05  # 5% failure rate
        try:
            resp = requests.post(
                "http://localhost:8000/predict",
                json={"prompt": f"{prompt} {i}", "fail": fail},
                timeout=5
            )
            if i % 20 == 0:
                print(f"  [{i}/{n}] Status: {resp.status_code}")
        except Exception as e:
            print(f"  [{i}/{n}] Error: {e}")
        
        # Small sleep to spread load over ~30 seconds
        time.sleep(0.15)
    print("Done!")

if __name__ == "__main__":
    generate_load()
