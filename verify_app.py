try:
    from app import create_app
    app = create_app()
    print("Verification Successful: App created successfully.")
    print("Registered Routes:")
    for rule in app.url_map.iter_rules():
        print(f"{rule.endpoint}: {rule.rule}")
except Exception as e:
    print(f"Verification Failed: {e}")
