"""Authenticated API routes for user profiles, images, addresses, passwords,
account status, and two-factor authentication.
"""
from typing import Annotated
from fastapi import APIRouter, Depends, Response, UploadFile, status
from fastapi.responses import StreamingResponse
from dependency_injector.wiring import Provide, inject
import io

from src.middlewares.auth_jwt import JWTCustom
from src.models.user_model import User
from src.models.address_model import Address
from src.dependency_injection.containers import Container
from src.services.mongodb_service import MongoAsyncService
from src.services.user_service import change_password, insert_address, get_address
from src.services.jwt_service import verify_token_from_requests
from src.services.totp_service import TOTP
import src.services.user_service as uSvc
#from src.dependency_injection.mongo_db import get_db

oauth2_scheme = JWTCustom(tokenUrl="/auth/sign-in")
router = APIRouter(
    tags=["user"],
    dependencies=[Depends(oauth2_scheme)])
#db_dependency = Annotated[AsyncDatabase, Depends(get_db)]
MongoSvc = Annotated[MongoAsyncService, Depends(Provide[Container.database_client])]
LogSvc = Annotated[TOTP, Depends(Provide[Container.totp])]

# Route to add an users
@router.get("/user", response_model_by_alias = False, response_model = User)
@inject
async def get_user(db: MongoSvc, email: Annotated[str, Depends(verify_token_from_requests)]):
    """Retrieve the authenticated user's profile.

    Args:
        db: Database service used to access the user record.
        email: Email address extracted from the authenticated request.

    Returns:
        The user profile, or a 404 response if the user is not found.
    """

    user = await uSvc.get_user(email, db.get_db())
    if user:
        return user
    else:
        return Response(status_code = status.HTTP_404_NOT_FOUND)

@router.post("/user/img")
@inject
async def add_user_image(file: UploadFile, db: MongoSvc, email: Annotated[str, Depends(verify_token_from_requests)]):
    """Upload a profile image for the authenticated user.

    Args:
        file: Image file received in the request.
        db: Database service used to store the image.
        email: Email address extracted from the authenticated request.

    Returns:
        A success response if the image is stored, otherwise a 400 response.
    """

    result = await uSvc.add_user_picture(email, db.get_db(), file = file, content_type = file.content_type)
    if result:
        return Response(status_code= status.HTTP_200_OK)
    else:
        return Response(status_code= status.HTTP_400_BAD_REQUEST)

@router.get("/user/img")
@inject
async def get_user_image(db: MongoSvc, email: Annotated[str, Depends(verify_token_from_requests)]):
    """Retrieve the authenticated user's profile image.

    Args:
        db: Database service used to retrieve the image.
        email: Email address extracted from the authenticated request.

    Returns:
        A streaming response containing the image, or a 400 response if unavailable.
    """

    result = await uSvc.get_user_picture(email, db.get_db())
    if result and result.picture:
        return StreamingResponse(io.BytesIO(result.picture), media_type= result.content_type)
    else:
        return Response(status_code= status.HTTP_400_BAD_REQUEST)

@router.put("/user", response_model = User, response_model_by_alias = False)
@inject
async def update_user(db: MongoSvc, model: User):
    """Update a user's profile.

    Args:
        db: Database service used to update the user record.
        model: User data to apply.

    Returns:
        The updated user profile, or a 404 response if the user is not found.
    """

    user = await uSvc.update_user(db.get_db(), model)
    if user:
        return user
    else:
        return Response(status_code=404)

@router.post("/user/change-password")
@inject
async def update_password(db: MongoSvc, password: str, email: Annotated[str, Depends(oauth2_scheme)]):
    """Change the authenticated user's password.

    Args:
        db: Database service used to update the password.
        password: New password to set.
        email: Email address extracted from the access token.

    Returns:
        A success response if the password is changed, otherwise a 400 response.
    """

    if await change_password(db.get_db(), email, password):
        return Response(status_code=status.HTTP_200_OK)
    else:
        return Response(status_code=status.HTTP_400_BAD_REQUEST)

@router.get("/user/2fa")
@inject
async def get_2f_code(email: Annotated[str, Depends(oauth2_scheme)], totp: LogSvc):
    """Generate a two-factor authentication code for the authenticated user.

    Args:
        email: Email address extracted from the access token.
        totp: Service used to generate the time-based code.

    Returns:
        The generated code, or a 404 response if no code is available.
    """

    totp_code = await totp.now(email, is_value_ascii = True)
    if totp_code:
        return Response(content=totp_code, media_type="plain/text")
    else:
        return Response(status_code = status.HTTP_404_NOT_FOUND)

@router.get("/user/2fa-verify")
@inject
async def verify_2f_code(code: str, email: Annotated[str, Depends(oauth2_scheme)], totp: LogSvc):
    """Verify a two-factor authentication code.

    Args:
        code: Code submitted for verification.
        email: Email address extracted from the access token.
        totp: Service used to verify the code.

    Returns:
        A success response if the code is valid, otherwise a 401 response.
    """

    if await totp.verify(code, email, is_value_ascii = True):
        return Response(status_code = status.HTTP_200_OK)
    else:
        return Response(status_code = status.HTTP_401_UNAUTHORIZED)

@router.post("/user/address", response_model_by_alias = False, response_model = Address)
@inject
async def create_address(db: MongoSvc, model: Address, email: Annotated[str, Depends(oauth2_scheme)]):
    """Create an address for the authenticated user.

    Args:
        db: Database service used to store the address.
        model: Address data to create.
        email: Email address extracted from the access token.

    Returns:
        The created address, or a 400 response if creation fails.
    """

    address = await insert_address(email, model, db.get_db())
    if address:
        return address
    else:
        return Response(status_code=status.HTTP_400_BAD_REQUEST)

@router.get("/user/address", response_model_by_alias = False, response_model = list[Address])
@inject
async def get_addresses(db: MongoSvc, email: Annotated[str, Depends(oauth2_scheme)]):
    """Retrieve the authenticated user's addresses.

    Args:
        db: Database service used to retrieve addresses.
        email: Email address extracted from the access token.

    Returns:
        The user's addresses, or a 404 response if none are found.
    """

    addresses = await get_address(db.get_db(), email)
    if addresses:
        return addresses
    else:
        return Response(status_code=404)

@router.put("/user/address")
@inject
async def update_address(db: MongoSvc, address: Address, email: Annotated[str, Depends(oauth2_scheme)]):
    """Update an address belonging to the authenticated user.

    Args:
        db: Database service used to update the address.
        address: Address data containing the updates.
        email: Email address extracted from the access token.

    Returns:
        A success response if the address is updated, otherwise a 400 response.
    """

    if await uSvc.update_address(db.get_db(), email, address):
        return Response(status_code=status.HTTP_200_OK)
    else:
        return Response(status_code=status.HTTP_400_BAD_REQUEST)

@router.post("/user/change-status")
@inject
async def change_status(db: MongoSvc, user_status: bool, email: Annotated[str, Depends(verify_token_from_requests)]):
    """Change the authenticated user's account status.

    Args:
        db: Database service used to update the user record.
        user_status: Whether to enable or disable the account.
        email: Email address extracted from the authenticated request.

    Returns:
        A success response if the status changes, otherwise a 412 response.
    """

    result = await uSvc.change_status(user_status, email, db.get_db())
    if result:
        return Response(status_code = status.HTTP_200_OK)
    else:
        return Response(status_code = status.HTTP_412_PRECONDITION_FAILED)
