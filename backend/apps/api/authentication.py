from rest_framework.authentication import SessionAuthentication


class SessionAuthenticationWithChallenge(SessionAuthentication):
    """Return a 401 challenge for unauthenticated session requests."""

    def authenticate_header(self, request):
        return "Session"
