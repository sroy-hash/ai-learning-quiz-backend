"""Job queue and worker: business rules and ownership checks. Owner: B3.

Calls repositories; never writes SQL. Tenant methods receive org_id from the token.
"""
