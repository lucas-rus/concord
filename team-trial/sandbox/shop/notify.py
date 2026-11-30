SENT = []


def send_email(to, body):
    SENT.append((to, body))
    return True
