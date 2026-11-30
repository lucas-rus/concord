def display_name(user):
    return user.get("name") or user["email"].split("@")[0]
