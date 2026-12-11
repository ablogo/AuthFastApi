"""API routes for generating and verifying time-based one-time passwords."""
from typing import Annotated, Optional
from fastapi import APIRouter, Depends, Response
from dependency_injector.wiring import Provide, inject

from src.dependency_injection.containers import Container
from src.middlewares.auth_roles_jwt import JWTCustom
from src.models.totp_model import TOTPOptions
import src.services.totp_service as securitySvc

oauth2_scheme = JWTCustom(tokenUrl="/auth/sign-in")
router = APIRouter(
    tags=["security"],
    dependencies=[Depends(oauth2_scheme)],
    prefix="/security")
TOTP = Annotated[securitySvc.TOTP, Depends(Provide[Container.totp])]

@router.get("/2fa-now/{options}")
@inject
async def get_2fa_code(totp: TOTP, options: TOTPOptions, secret: Optional[str] = None):
    """Generate a current time-based one-time password.

    Args:
        totp: Service used to generate the code, dependency injection is used to create an instance.
        options: Options controlling the generated code's format.
        secret: Optional secret to use when generating the code.

    Returns:
        The generated code, or a 404 response if no code is available.
    """

    is_ascii = True if options is TOTPOptions.ascii else False
    totp_code = await totp.now(secret, is_ascii)
    if totp_code:
        return Response(content=totp_code, media_type="plain/text")
    else:
        return Response(status_code=404)

@router.get("/2fa-at")
@inject
async def get_2fa_code_at(time: int, totp: TOTP, secret: Optional[str] = None):
    """Generate a time-based one-time password for the specified time.

    Args:
        time: Time value used to generate the code.
        totp: Service used to generate the code, dependency injection is used to create an instance.
        secret: Optional secret to use when generating the code.

    Returns:
        The generated code, or a 404 response if no code is available.
    """

    otp_code = await totp.at(time, secret)
    if otp_code:
        return Response(content=otp_code, media_type="plain/text")
    else:
        return Response(status_code=404)

@router.get("/2fa-verify")
@inject
async def verify_2fa_code(code: str, totp: TOTP, secret: Optional[str] = None):
    """Verify a time-based one-time password.

    Args:
        code: Code to verify.
        totp: Service used to generate the code, dependency injection is used to create an instance.
        secret: Optional secret to use during verification.

    Returns:
        A 200 response if the code is valid, otherwise a 401 response.
    """

    result = await totp.verify(code, secret)
    if result:
        return Response(status_code=200)
    else:
        return Response(status_code=401)
