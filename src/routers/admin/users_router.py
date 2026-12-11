"""Administrative API routes for managing users and their addresses."""
from typing import Annotated
from fastapi import APIRouter, Depends, Response
from pymongo.asynchronous.database import AsyncDatabase
from log2mongo import log2mongo
from dependency_injector.wiring import Provide, inject

from src.models.user_model import User
from src.models.address_model import Address
from src.services.user_service import change_password, get_address, insert_address
from src.dependency_injection.mongo_db import get_db
from src.middlewares.auth_roles_jwt import JWTCustom
from src.dependency_injection.containers import Container
import src.services.user_service as uSvc

oauth2_scheme = JWTCustom(tokenUrl="/auth/sign-in")
router = APIRouter(
    tags=["admin"],
    dependencies=[Depends(oauth2_scheme)],
    prefix="/admin")
MongoSvc = Annotated[AsyncDatabase, Depends(get_db)]
LogSvc = Annotated[log2mongo, Depends(Provide[Container.logging])]

@router.get("/user", response_model= User)
@inject
async def get_user(email: str, db: MongoSvc, log: LogSvc, response: Response) -> User | None:
    """Retrieve a user by email address.

    Args:
        email: Email address of the user to retrieve.
        db: Database connection used to access the user record.
        log: log2mongo package used to record logs in mongoDb, dependency injection is used to create an instance.
        response: FastAPI Response object.

    Returns:
        The matching user, or None if no user is found or an error occurs.
    """

    try:
        user = await uSvc.get_user(email, db)
        if user:
            return user
        response.status_code = 404

    except Exception as e:
        log.logger.error(e)

@router.get("/users")
@inject
async def get_users(db: MongoSvc, log: LogSvc, response: Response) -> list[User] | None:
    """Retrieve all users.

    Args:
        db: Database connection used to access user records.
        log: log2mongo package used to record logs in mongoDb, dependency injection is used to create an instance.
        response: FastAPI Response object.

    Returns:
        A list of users, or None if no users are found or an error occurs.
    """

    try:
        users = await uSvc.get_users(db)
        if users:
            return users
        response.status_code = 404

    except Exception as e:
        log.logger.error(e)

@router.post("/users")
@inject
async def create_user(model: User, db: MongoSvc, log: LogSvc, response: Response):
    """Create a user from the supplied model.

    Args:
        model: User data to create.
        db: Database connection used to create the user.
        log: Logger used to record logs.
        response: FastAPI Response object.

    Returns:
        The created user, or None if creation fails or an error occurs.
    """

    try:
        user = await uSvc.create_user(db, model)
        if user:
            return user
        response.status_code = 400

    except Exception as e:
        log.logger.error(e)

@router.put("/users", response_model_exclude={"created_at"})
@inject
async def update_user(model: User, db: MongoSvc, log: LogSvc, response: Response):
    """Update an existing user.

    Args:
        model: User data containing the updates.
        db: Database connection used to update the user.
        log: log2mongo package used to record logs in mongoDb, dependency injection is used to create an instance.
        response: FastAPI Response object.

    Returns:
        None. The response status is set to 200 on success or 400 if the update fails.
    """

    try:
        result = await uSvc.update_user(db, model)
        if result:
            response.status_code = 200
            return
        response.status_code = 400

    except Exception as e:
        log.logger.error(e)

@router.delete("/users")
@inject
async def delete_user(email: str, db: MongoSvc, log: LogSvc, response: Response):
    """Delete a user by email address.

    Args:
        email: Email address of the user to delete.
        db: Database connection used to delete the user.
        log: log2mongo package used to record logs in mongoDb, dependency injection is used to create an instance.
        response: FastAPI Response object.

    Returns:
        None. The response status is set to 200 on success or 400 if deletion fails.
    """

    try:
        if await uSvc.deleted_user(db, email):
            response.status_code = 200
            return
        response.status_code = 400

    except Exception as e:
        log.logger.error(e)

@router.post("/user/change-password")
@inject
async def update_password(email: str, password: str, db: MongoSvc, log: LogSvc, response: Response):
    """Change a user's password.

    Args:
        email: Email address of the user whose password should change.
        password: New password to set.
        db: Database connection used to update the password.
        log: log2mongo package used to record logs in mongoDb, dependency injection is used to create an instance.
        response: FastAPI Response object.

    Returns:
        None. The response status is set to 200 on success or 400 if the change fails.
    """

    try:
        if await change_password(db, email, password):
            response.status_code = 200
            return
        response.status_code = 400

    except Exception as e:
        log.logger.error(e)

@router.post("/users/address")
@inject
async def create_address(email: str, address: Address, db: MongoSvc, log: LogSvc, response: Response) -> Address | None:
    """Create an address for a user.

    Args:
        email: Email address of the user to associate with the address.
        address: Address data to create.
        db: Database connection used to store the address.
        log: log2mongo package used to record logs in mongoDb, dependency injection is used to create an instance.
        response: FastAPI Response object.

    Returns:
        The created address, or None if creation fails or an error occurs.
    """

    try:
        new_address = await insert_address(email, address, db)
        if new_address:
            return new_address
        response.status_code = 400

    except Exception as e:
        log.logger.error(e)

@router.get("/user/address")
@inject
async def get_addresses(email: str, db: MongoSvc, log: LogSvc, response : Response) -> list[Address] | None:
    """Retrieve a user's addresses.

    Args:
        email: Email address of the user whose addresses to retrieve.
        db: Database connection used to access the addresses.
        log: log2mongo package used to record logs in mongoDb, dependency injection is used to create an instance.
        response: FastAPI Response object.

    Returns:
        The user's addresses, or None if none are found or an error occurs.
    """

    try:
        addresses = await get_address(db, email)
        if addresses:
            return addresses
        response.status_code = 404

    except Exception as e:
        log.logger.error(e)

@router.put("/user/address")
@inject
async def update_address(email: str, address: Address, db: MongoSvc, log: LogSvc, response: Response):
    """Update an address belonging to a user.

    Args:
        email: Email address of the user associated with the address.
        address: Address data containing the updates.
        db: Database connection used to update the address.
        log: log2mongo package used to record logs in mongoDb, dependency injection is used to create an instance.
        response: FastAPI Response object.

    Returns:
        None. The response status is set to 200 on success or 400 if the update fails.
    """

    try:
        if await uSvc.update_address(db, email, address):
            response.status_code = 200
            return
        response.status_code = 400

    except Exception as e:
        log.logger.error(e)
