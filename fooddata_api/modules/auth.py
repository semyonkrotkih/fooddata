"""Sign-in with Google and Apple, and the API's own session tokens.

The app signs in with the provider on the device and sends the provider's ID token (a JWT)
to /auth/google or /auth/apple. The token is verified here against the provider's public
keys, the user is looked up (or created) in [dbo].[Users], and the API returns its own
session token. Every other endpoint requires that token as "Authorization: Bearer <token>";
the CurrentUser dependency verifies it and gives the endpoint the signed-in user.

Microsoft (Entra ID) sign-in goes through the container app's built-in authentication
instead: the app signs in with Entra, posts the tokens to /.auth/login/aad, and calls
/auth/microsoft with the X-ZUMO-AUTH session token Easy Auth returns. Easy Auth validates
that token and adds the X-MS-CLIENT-PRINCIPAL* headers, which sign_in_with_microsoft reads.

Provider tokens are not used as session tokens because they expire quickly (Apple's after
10 minutes, Google's after an hour) and Apple's cannot be refreshed on the device.
"""
import base64
import json
from datetime import datetime, timedelta, timezone
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from config import APPLE_AUDIENCES, EASY_AUTH_ENABLED, GOOGLE_CLIENT_IDS, JWT_SECRET, SESSION_TTL_DAYS
from contracts.fooddata_contracts import User
from modules import user_provider

GOOGLE_ISSUERS = ["https://accounts.google.com", "accounts.google.com"]
APPLE_ISSUER = "https://appleid.apple.com"

# The clients cache the providers' signing keys and refetch them when a token names an unknown key
_google_keys = jwt.PyJWKClient("https://www.googleapis.com/oauth2/v3/certs", cache_jwk_set=True, lifespan=3600)
_apple_keys = jwt.PyJWKClient("https://appleid.apple.com/auth/keys", cache_jwk_set=True, lifespan=3600)

SESSION_ISSUER = "fooddata-api"
SESSION_ALGORITHM = "HS256"


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=detail,
                         headers={"WWW-Authenticate": "Bearer"})


def _verify_provider_token(token: str, keys: jwt.PyJWKClient, audience: list[str], issuer: str | list[str]) -> dict:
    try:
        signing_key = keys.get_signing_key_from_jwt(token)
        return jwt.decode(token, signing_key.key, algorithms=["RS256"], audience=audience, issuer=issuer,
                          options={"require": ["exp", "iat", "iss", "aud", "sub"]})
    except jwt.PyJWKClientConnectionError:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Could not fetch the sign-in provider's keys")
    except jwt.PyJWTError as e:
        raise _unauthorized(f"Invalid sign-in token: {e}")


def sign_in_with_google(id_token: str) -> User:
    if not GOOGLE_CLIENT_IDS:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Google sign-in is not configured")
    claims = _verify_provider_token(id_token, _google_keys, GOOGLE_CLIENT_IDS, GOOGLE_ISSUERS)
    email = claims.get("email") if claims.get("email_verified") else None
    return user_provider.get_or_create("google", claims["sub"], email, claims.get("name"))


def sign_in_with_apple(identity_token: str, full_name: str | None) -> User:
    claims = _verify_provider_token(identity_token, _apple_keys, APPLE_AUDIENCES, APPLE_ISSUER)
    return user_provider.get_or_create("apple", claims["sub"], claims.get("email"), full_name or None)


# Easy Auth maps some claim names to their long schema forms, so both spellings are checked
_EMAIL_CLAIMS = ("email", "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/emailaddress",
                 "preferred_username", "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/upn")
_NAME_CLAIMS = ("name", "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/name")


def sign_in_with_microsoft(request: Request) -> User:
    """Signs in the Entra ID user that Easy Auth authenticated for this request.

    Easy Auth sets these headers only for requests it authenticated, and clients cannot set
    them themselves; that guarantee holds only behind Easy Auth, hence EASY_AUTH_ENABLED.
    """
    if not EASY_AUTH_ENABLED:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                            detail="Microsoft sign-in is not configured")
    user_id = request.headers.get("X-MS-CLIENT-PRINCIPAL-ID")
    if request.headers.get("X-MS-CLIENT-PRINCIPAL-IDP") != "aad" or not user_id:
        raise _unauthorized("Not signed in with Microsoft")

    claims: dict[str, str] = {}
    principal = request.headers.get("X-MS-CLIENT-PRINCIPAL")
    if principal:
        try:
            decoded = json.loads(base64.b64decode(principal))
            claims = {c["typ"]: c["val"] for c in decoded.get("claims", []) if "typ" in c and "val" in c}
        except (ValueError, TypeError, KeyError):
            claims = {}
    email = next((claims[t] for t in _EMAIL_CLAIMS if claims.get(t)), None)
    name = next((claims[t] for t in _NAME_CLAIMS if claims.get(t)), None) \
        or request.headers.get("X-MS-CLIENT-PRINCIPAL-NAME")
    return user_provider.get_or_create("microsoft", user_id, email, name)


def issue_session_token(user: User) -> str:
    now = datetime.now(timezone.utc)
    claims = {
        "iss": SESSION_ISSUER,
        "sub": str(user.Id),
        "iat": now,
        "exp": now + timedelta(days=SESSION_TTL_DAYS),
        "email": user.Email,
        "name": user.Name,
    }
    return jwt.encode(claims, JWT_SECRET, algorithm=SESSION_ALGORITHM)


# auto_error=False so a missing header gets the same 401 as an invalid token
_bearer = HTTPBearer(auto_error=False)


def get_current_user(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)]) -> User:
    """Verifies the request's session token and returns the signed-in user.

    FastAPI caches dependencies per request, so an endpoint that both sits on the protected
    router and declares a CurrentUser parameter verifies the token only once.
    """
    if credentials is None:
        raise _unauthorized("Not signed in")
    try:
        claims = jwt.decode(credentials.credentials, JWT_SECRET, algorithms=[SESSION_ALGORITHM],
                            issuer=SESSION_ISSUER, options={"require": ["exp", "iss", "sub"]})
    except jwt.ExpiredSignatureError:
        raise _unauthorized("Session expired")
    except jwt.PyJWTError:
        raise _unauthorized("Invalid session token")
    return User(Id=int(claims["sub"]), Email=claims.get("email"), Name=claims.get("name"))


# Add `user: CurrentUser` to an endpoint's parameters to get the signed-in user (user.Id)
CurrentUser = Annotated[User, Depends(get_current_user)]
