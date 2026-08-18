"""Put some starting prices in the database. Run once: python seed_prices.py"""

import db

SEED = {
    "london": 799,
    "paris": 899,
    "tokyo": 1400,
    "berlin": 499,
    "sydney": 2999,
}

if __name__ == "__main__":
    db.init_db()
    for city, price in SEED.items():
        db.set_price(city, price)
    print("Prices in the database:")
    for city, price in db.all_prices():
        print(f"  {city:10s} ${price:.2f}")
