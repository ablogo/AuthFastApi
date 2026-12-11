"""
User-related database operations.

This module provides CRUD-style operations for users, profile pictures,
addresses, passwords, account status, and online status using an
asynchronous MongoDB database.
"""
from dependency_injector.wiring import Provide, inject
from fastapi import UploadFile
from pymongo.asynchronous.database import AsyncDatabase
from bson import ObjectId, Binary
from log2mongo import log2mongo

from src.services.crypto_service import CryptoService
from src.services.jwt_service import get_email
from src.models.user_picture import UserPicture
from src.models.user_model import User
from src.models.address_model import Address
from src.dependency_injection.containers import Container

crypto_service: CryptoService = Provide[Container.crypto_service]
log_service: log2mongo = Provide[Container.logging]
users_collection = Container.config.d.DB_USERS_COLLECTION()
users_pics_collection = Container.config.d.DB_USERS_PICTURES_COLLECTION()

@inject
async def get_user(email: str, db: AsyncDatabase, log = log_service) -> User | None:
    """
    Retrieve a user by email address.

    Args:
        email (str): Email address used to identify the user.
        db (AsyncDatabase): Asynchronous MongoDB database instance.
        log: log2mongo package used to record logs in mongoDb, dependency injection is used to create an instance.

    Returns:
        User | None: The matching user, or None when no user is found.
    """
    
    try:
        user_db = await db[users_collection].find_one({"email": email})
        if user_db is not None:
            return User(**user_db)
        else:
            return None
    except Exception as e:
        log.logger.error(e)

@inject
async def get_user_picture(email: str, db: AsyncDatabase, log = log_service) -> UserPicture | None:
    """
    Retrieve the profile picture associated with a user.

    Args:
        email (str): Email address used to identify the user.
        db (AsyncDatabase): Asynchronous MongoDB database instance.
        log: log2mongo package used to record logs in mongoDb, dependency injection is used to create an instance.

    Returns:
        UserPicture | None: The user's picture record, or None if unavailable.
    """

    try:
        user_db = await db[users_collection].find_one({"email": email})
        if user_db is not None:
            user_picture = await db[users_pics_collection].find_one({"_id": user_db["_id"]})
            if user_db is not None:
                return UserPicture.model_validate(user_picture)
        return None
    except Exception as e:
        log.logger.error(e)

@inject
async def get_users(db: AsyncDatabase, log = log_service) -> list[User] | None:
    """
    Retrieve all users from the database.

    Args:
        db (AsyncDatabase): Asynchronous MongoDB database instance.
        log: log2mongo package used to record logs in mongoDb, dependency injection is used to create an instance.

    Returns:
        list[User] | None: A list of users, or an empty list if retrieval fails.
    """

    try:
        users = list()
        if (users_db := await db[users_collection].find({}).to_list()) is not None:
            users = [User(**x) for x in users_db]
            return users
    except Exception as e:
        log.logger.error(e)
    return users

@inject
async def add_user_picture(email: str, db: AsyncDatabase, file: UploadFile | None = None, pic_url: str | None = None, content_type: str | None = None, log = log_service) -> bool:
    """
    Add or update a user's profile picture.

    Args:
        email (str): Email address used to identify the user.
        db (AsyncDatabase): Asynchronous MongoDB database instance.
        file (UploadFile | None, optional): Uploaded image file.
        pic_url (str | None, optional): URL of an externally hosted picture.
        content_type (str | None, optional): MIME type of an uploaded picture.
        log: log2mongo package used to record logs in mongoDb, dependency injection is used to create an instance.

    Returns:
        bool: True when the picture record is inserted or updated successfully;
            otherwise, False.
    """

    try:
        result = False
        user_bd = await db[users_collection].find_one({"email": email})

        if user_bd:
            user_picture = await db[users_pics_collection].find_one({"_id": user_bd["_id"]})
            user_pic = UserPicture(
                id = user_bd["_id"]
            )

            if file:
                img = await file.read()

                if user_picture is not None:
                    query_filter = {"_id": user_bd["_id"]}
                    update_op = { "$set": { "picture": Binary(img), "content_type": content_type, "picture_url": "" }}
                    op_result = await db[users_pics_collection].update_one(query_filter, update_op)

                    if op_result.modified_count > 0:
                        result = True
                else:
                    user_pic.picture = Binary(img)
                    op_result = await db[users_pics_collection].insert_one(user_pic.model_dump(by_alias=True))

                    if op_result.inserted_id is not None:
                        result = True
            elif pic_url:
                if user_picture is not None:
                    query_filter = { "_id": user_bd["_id"] }
                    update_op = { "$set": { "picture_url": pic_url, "content_type": "text/plain", "picture": None }}
                    op_result = await db[users_pics_collection].update_one(query_filter, update_op)

                    if op_result.modified_count > 0:
                        result = True
                else:
                    user_pic.picture_url = pic_url
                    op_result = await db[users_pics_collection].insert_one(user_pic.model_dump(by_alias=True))

                    if op_result.inserted_id is not None:
                        result = True

    except Exception as e:
        log.logger.error(e)
    return result

@inject
async def create_user(db: AsyncDatabase, user: User, crypto = crypto_service, log = log_service) -> User | None:
    """
    Create a new user account.

    Args:
        db (AsyncDatabase): Asynchronous MongoDB database instance.
        user (User): User model containing the account details.
        crypto (CryptoService): Password hashing service.
        log: log2mongo package used to record logs in mongoDb, dependency injection is used to create an instance.

    Returns:
        User | None: The newly created user, or None if the email already exists
            or account creation fails.
    """

    try:
        user_bd = await db[users_collection].find_one({"email": user.email})
        if user_bd is None:
            user.password = await crypto.get_psw_hash(user.password)
            result = await db[users_collection].insert_one(user.model_dump(exclude={"id"}))
            us = await db[users_collection].find_one({ "_id": result.inserted_id })
            user = User.model_validate(us)
            return user
        else:
            return None
    except Exception as e:
        log.logger.error(e)

@inject
async def deleted_user(db: AsyncDatabase, email: str, log = log_service) -> bool:
    """
    Delete a user account by email address.

    Args:
        db (AsyncDatabase): Asynchronous MongoDB database instance.
        email (str): Email address of the account to delete.
        log: log2mongo package used to record logs in mongoDb, dependency injection is used to create an instance.

    Returns:
        bool: True when a user record is deleted; otherwise, False.
    """

    try:
        result = False
        operation_result = await db[users_collection].delete_one({"email": email})

        if operation_result.deleted_count > 0:
            result = True

    except Exception as e:
        log.logger.error(e)
    return result

@inject
async def disabled_user(db: AsyncDatabase, email: str, log = log_service) -> bool:
    """
    Attempt to update a user's disabled status.

    Args:
        db (AsyncDatabase): Asynchronous MongoDB database instance.
        email (str): Email address used to identify the user.
        log: log2mongo package used to record logs in mongoDb, dependency injection is used to create an instance.

    Returns:
        bool: True when the disabled status is updated successfully; otherwise, False.
    """

    try:
        result = False
        user_db = await db[users_collection].find_one({"email": email})

        if user_db is None:
            query_filter = {"email": email}
            update_op = { "$set": { "disabled": False }}
            op_result = await db[users_collection].update_one(query_filter, update_op)

            if op_result.modified_count > 0:
                result = True

    except Exception as e:
        log.logger.error(e)
    return result

@inject
async def update_user(db: AsyncDatabase, model: User, log = log_service) -> User | None:
    """
    Update fields for an existing user.

    Args:
        db (AsyncDatabase): Asynchronous MongoDB database instance.
        model (User): User model containing the updated values.
        log: log2mongo package used to record logs in mongoDb, dependency injection is used to create an instance.

    Returns:
        User | None: The updated user, or None if no update occurs or an error
            is encountered.
    """

    try:
        user_db = await db[users_collection].find_one({"email": model.email})
        user = None

        if user_db is not None:
            m = model.model_dump(exclude={"password"})
            update_fields= {}
            for key, value in m:
                if key in user_db and user_db[key] != value:
                    update_fields[key]= value
                elif key not in user_db:
                    update_fields[key]= value

                if update_fields:
                    update_result = await db[users_collection].update_one({ "_id": ObjectId(model.id) }, { "$set": update_fields })
                    if update_result.modified_count > 0:
                        user = User(**user_db)
    except Exception as e:
        log.logger.error(e)
    return user

@inject
async def get_user_by_token(db: AsyncDatabase, token: str, log = log_service) -> User | None:
    """
    Retrieve a user from an authentication token.

    Args:
        db (AsyncDatabase): Asynchronous MongoDB database instance.
        token (str): Authentication token containing the user's email.
        log: log2mongo package used to record logs in mongoDb, dependency injection is used to create an instance.

    Returns:
        User | None: The matching user, or None if the token does not identify
            an existing user.
    """

    try:
        email = get_email(token)
        user_bd = await db[users_collection].find_one({"email": email})
        if user_bd is not None:
            return User.model_validate(user_bd)
        else:
            return None
    except Exception as e:
        log.logger.error(e)

@inject
async def change_password(db: AsyncDatabase, email: str, new_password: str, crypto = crypto_service, log = log_service) -> bool:
    """
    Change a user's password.

    Args:
        db (AsyncDatabase): Asynchronous MongoDB database instance.
        email (str): Email address used to identify the user.
        new_password (str): New plaintext password to hash and store.
        crypto (CryptoService, optional): Password hashing service.
        log: log2mongo package used to record logs in mongoDb, dependency injection is used to create an instance.

    Returns:
        bool: True when the password is updated successfully; otherwise, False.
    """

    try:
        result = False
        user_db = await db[users_collection].find_one({"email": email})

        if user_db is not None:
            query_filter = { "email": email }
            update_op = { "$set": { "password": await crypto.get_psw_hash(new_password) }}

            if (await db[users_collection].update_one(query_filter, update_op)).modified_count > 0:
                result = True

    except Exception as e:
        log.logger.error(e)
    return result

@inject
async def insert_address(email: str, address: Address, db: AsyncDatabase, log = log_service) -> Address | None:
    """
    Add an address to a user's address list.

    Args:
        email (str): Email address used to identify the user.
        address (Address): Address model to add.
        db (AsyncDatabase): Asynchronous MongoDB database instance.
        log: log2mongo package used to record logs in mongoDb, dependency injection is used to create an instance.

    Returns:
        Address | None: The inserted address, or None if insertion fails.
    """

    try:
        result = None
        user_db = await db[users_collection].find_one({"email": email})

        if user_db is not None:
            query_filter = { "email": email }
            new_address = address.model_dump()
            id = new_address.pop("id")
            new_address.update({ "_id": id })
            update_op = { "$push": { "address": new_address }}
            updated_result = await db[users_collection].update_one(query_filter, update_op)

            if updated_result.modified_count > 0:
                result = address

    except Exception as e:
        log.logger.error(e)
    return result

@inject
async def get_address(db: AsyncDatabase, email: str, log = log_service) -> list[Address] | None:
    """
    Retrieve all addresses associated with a user.

    Args:
        db (AsyncDatabase): Asynchronous MongoDB database instance.
        email (str): Email address used to identify the user.
        log: log2mongo package used to record logs in mongoDb, dependency injection is used to create an instance.

    Returns:
        list[Address] | None: List of addresses, or None if retrieval fails or no address data is found.
    """

    try:
        addresses = None
        query = { "email": email }
        projection = { "address": 1, "_id": 0 }
        result = await db[users_collection].find_one(query, projection)
        addresses = [Address.model_validate(item) for item in result["address"]] # type: ignore

    except Exception as e:
        log.logger.error(e)
    return addresses

@inject
async def update_address(db: AsyncDatabase, email: str, address: Address, log = log_service) -> bool:
    """
    Update an existing address in a user's address list.

    Args:
        db (AsyncDatabase): Asynchronous MongoDB database instance.
        email (str): Email address used to identify the user.
        address (Address): Address model containing the values to store.
        log: log2mongo package used to record logs in mongoDb, dependency injection is used to create an instance.

    Returns:
        bool: True when an existing address is matched or modified; otherwise, False.
    """

    try:
        result = False
        updated_address = address.model_dump(by_alias = True)

        query_filter = { "email": email, "address._id": address.id }
        update_op =  {"$set": { "address.$[elem]": updated_address }}
        array_filter = [{ "elem._id": address.id }]
        updated_result = await db[users_collection].update_one(query_filter, update_op, array_filters = array_filter)

        if updated_result.matched_count > 0 or updated_result.modified_count > 0:
            result = True

    except Exception as e:
        log.logger.error(e)
    return result

@inject
async def change_status(status: bool, email: str, db: AsyncDatabase, log = log_service) -> bool:
    """
    Update a user's online status.

    Args:
        status (bool): New online status.
        email (str): Email address used to identify the user.
        db (AsyncDatabase): Asynchronous MongoDB database instance.
        log: log2mongo package used to record logs in mongoDb, dependency injection is used to create an instance.

    Returns:
        bool: True when the status is updated successfully; otherwise, False.
    """

    result = False
    try:
        user_db = await db[users_collection].find_one({"email": email})

        if user_db is not None:
            query_filter = { "email": email }
            update_op = { "$set": { "online": status }}
            op_result = await db[users_collection].update_one(query_filter, update_op)

            if op_result.modified_count > 0:
                result = True

    except Exception as e:
        log.logger.error(e)
    return result
