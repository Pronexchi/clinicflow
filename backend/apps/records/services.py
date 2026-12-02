import logging
from datetime import datetime
from datetime import timezone as dt_timezone

from pymongo import DESCENDING
from pymongo.errors import PyMongoError
from rest_framework import serializers
from rest_framework.exceptions import APIException

from .mongo import get_collection

# Ponto único de auditoria: na Fase 5 estas linhas passam a ser gravadas no banco.
audit = logging.getLogger("clinicflow.audit")


class RecordUnavailable(APIException):
    status_code = 503
    default_detail = "O prontuário está temporariamente indisponível. Tente novamente em instantes."
    default_code = "record_unavailable"


def _collection():
    try:
        return get_collection()
    except PyMongoError as exc:
        raise RecordUnavailable() from exc


def serialize(document: dict) -> dict:
    return {
        "id": str(document["_id"]),
        "patient_id": document["patient_id"],
        "author_name": document["author_name"],
        "professional_name": document["professional_name"],
        "specialty": document["specialty"],
        "appointment_id": document.get("appointment_id"),
        "text": document["text"],
        "created_at": serializers.DateTimeField().to_representation(document["created_at"]),
    }


def add_evolution(*, patient, author, professional, text, appointment_id=None) -> dict:
    document = {
        "patient_id": patient.pk,
        "author_id": author.pk,
        "author_name": author.get_full_name() or author.username,
        "professional_id": professional.pk,
        "professional_name": professional.name,
        "specialty": professional.specialty,
        "appointment_id": appointment_id,
        "text": text,
        "created_at": datetime.now(dt_timezone.utc),
    }
    try:
        _collection().insert_one(document)  # preenche document["_id"]
    except PyMongoError as exc:
        raise RecordUnavailable() from exc
    audit.info("AUDIT action=record_write user=%s patient=%s", author.pk, patient.pk)
    return document


def list_evolutions(*, patient, user, page: int, page_size: int) -> dict:
    try:
        collection = _collection()
        query = {"patient_id": patient.pk}
        count = collection.count_documents(query)
        cursor = (
            collection.find(query)
            .sort([("created_at", DESCENDING), ("_id", DESCENDING)])
            .skip((page - 1) * page_size)
            .limit(page_size)
        )
        results = [serialize(document) for document in cursor]
    except PyMongoError as exc:
        raise RecordUnavailable() from exc
    audit.info("AUDIT action=record_read user=%s patient=%s", user.pk, patient.pk)
    return {"count": count, "page": page, "page_size": page_size, "results": results}


def count_evolutions(patient_id: int) -> int:
    try:
        return _collection().count_documents({"patient_id": patient_id})
    except PyMongoError as exc:
        raise RecordUnavailable() from exc
