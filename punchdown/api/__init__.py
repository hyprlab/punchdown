"""What programs use instead of the pages: the REST API at /api/v1 (rest.py)
and an MCP server for assistants at /mcp (mcp.py).

Both offer the same operations, written once in operations.py, with their
answers built in library.py. A token (tokens.py) is the only way in: neither
address looks at the session cookie, so a page on another site can't use
someone's sign-in here, and a token opens nothing but these two.
"""
