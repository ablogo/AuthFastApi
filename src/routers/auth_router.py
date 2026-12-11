"""Authentication API routes.

Provides endpoints for user registration, password-based sign-in,
and access-token validation.
"""
from typing import Annotated
from fastapi import APIRouter, Depends, Request, Response, status
from fastapi.security import OAuth2PasswordRequestForm
from dependency_injector.wiring import Provide, inject
from log2mongo import log2mongo

from src.middlewares.auth_jwt import JWTCustom
from src.models.sign_up_model import SignUp
from src.models.user_model import User
from src.services.mongodb_service import MongoAsyncService
from src.dependency_injection.containers import Container
from src.services.login_service import login
from src.services.user_service import create_user

router = APIRouter(
    tags=["auth"],
    prefix="/auth"
)
oauth2_scheme = JWTCustom(tokenUrl="/auth/sign-in")
MongoSvc = Annotated[MongoAsyncService, Depends(Provide[Container.database_client])]
LogSvc = Annotated[log2mongo, Depends(Provide[Container.logging])]

@router.post("/sign-up")
@inject
async def sign_up(model: SignUp, db: MongoSvc, log: LogSvc, request: Request):
    """
    Register a new user account.

    Args:
        model (SignUp): Registration data containing the user's name, email, and password.
        db (MongoSvc): Injected MongoDB service used to access the database.
        log: log2mongo package used to record logs in mongoDb, dependency injection is used to create an instance.
        request (FastAPI Request): Incoming HTTP request used to retrieve the client IP address.

    Returns:
        Response: An HTTP 200 response containing the created user as JSON, or an HTTP 400 response with an error message.
    """

    try:
        client_host = request.client.host # type: ignore
        log.logger.info(f"{ model.email } sign-up from ip: { client_host }")
        content = ""
        status_code = status.HTTP_400_BAD_REQUEST
        media_type = "text/plain"

        new_user = await create_user(db.database, User(
            name = model.name,
            email = model.email,
            password = model.password,
            issuer = "",
            disabled = False)
        )
        if new_user:
            content = new_user.model_dump_json()
            status_code = status.HTTP_200_OK
            media_type = "application/json"
        else:
            content = "Unable to create user"

    except Exception as e:
        log.logger.error(e)
    return Response(content, status_code, media_type = media_type)

@router.post("/sign-in")
@inject
async def sign_in(form_data: Annotated[OAuth2PasswordRequestForm, Depends()], db: MongoSvc, log: LogSvc, request: Request):
    """
    Authenticate a user and issue a JWT token.

    Args:
        form_data (OAuth2PasswordRequestForm): OAuth2 credentials containing the username and password.
        db (MongoSvc): Injected MongoDB service used to access the database.
        log: log2mongo package used to record logs in mongoDb, dependency injection is used to create an instance.
        request (FastAPI Request): Incoming HTTP request used to retrieve the client IP address.

    Returns:
        Response: An HTTP 200 response containing the token as JSON, an HTTP 412 response when login credentials are valid but preconditions fail, 
        or an HTTP 401 response for authentication failures.
    """

    try:
        client_host = request.client.host # type: ignore
        log.logger.info(f"{ form_data.username } login from ip: { client_host }")
        content = None
        status_code = status.HTTP_401_UNAUTHORIZED
        media_type = "text/plain"

        result, token = await login(form_data.username, form_data.password, db.database)
        if token:
            content = token.model_dump_json()
            status_code = status.HTTP_200_OK
            media_type = "application/json"
        elif result and token is None:
            status_code = status.HTTP_412_PRECONDITION_FAILED

    except Exception as e:
        log.logger.error(e)
    return Response(content, status_code, media_type = media_type)

@router.post("/validate-token")
@inject
async def validate_token(log: LogSvc, email: Annotated[str, Depends(oauth2_scheme)]):
    """
    Validate the authenticated user's email extracted from a bearer token.

    Args:
        log: log2mongo package used to record logs in mongoDb, dependency injection is used to create an instance.
        email (str): Email address extracted and validated from the JWT bearer token by the OAuth2 JWT dependency.

    Returns:
        Response: An HTTP 200 plain-text response containing the email when validation succeeds, or an HTTP 401 response otherwise.
    """

    try:
        status_code = status.HTTP_401_UNAUTHORIZED
        if email:
            status_code = status.HTTP_200_OK
    except Exception as e:
        log.logger.error(e)
    return Response(email, status_code, media_type = "text/plain")
