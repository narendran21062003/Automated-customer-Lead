import argparse
from src.services.pipeline import run_pipeline

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Lead Intelligence Engine Pipeline")
    parser.add_argument("--niche", type=str, default="Restaurants")
    parser.add_argument("--location", type=str, default="Tirunelveli")
    parser.add_argument("--max_results", type=int, default=5)
    parser.add_argument("--headless", type=str, default="True")
    args = parser.parse_args()
    
    is_headless = args.headless.lower() == "true"
    run_pipeline(args.niche, args.location, max_results=args.max_results, headless=is_headless)
