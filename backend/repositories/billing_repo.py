"""Billing repository stub. Full implementation is proprietary."""
class BillingRepository:
    def __init__(self, db):
        self.db = db
    async def list_plans(self):
        return []
    async def get_subscription(self, user_id):
        return None
    async def provision_new_user(self, user_id):
        pass
    async def get_plan_by_id(self, plan_id):
        return None
    async def get_or_create_balance(self, user_id):
        return None
    async def list_query_logs(self, user_id, limit=50):
        return []
    async def list_transactions(self, user_id, limit=50):
        return []
