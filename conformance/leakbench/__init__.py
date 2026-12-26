"""G7 anonymization leak benchmark (planning/03 §G7).

Seeded synthetic fixtures -> real ASGI gateway -> recording provider stub.
A leak is the exact seeded string appearing in any captured provider-bound body.
"""
