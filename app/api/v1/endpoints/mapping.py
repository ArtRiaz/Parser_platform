from typing import List

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import get_mapping_repo, get_current_user
from app.db.repositories.mapping_repo import MappingRepository
from app.models.schemas import FieldMappingConfigSchema
from app.utils.logger import get_logger

router = APIRouter()
logger = get_logger(__name__)


@router.post(
    "/mappings",
    response_model=dict,  # TODO: MappingCreateResponseSchema
    status_code=status.HTTP_201_CREATED,
    summary="Create field mapping template",
)
async def create_mapping(
    mapping: FieldMappingConfigSchema,
    mapping_repo: MappingRepository = Depends(get_mapping_repo),
    current_user: dict = Depends(get_current_user),
):
    """
    Create new field mapping configuration.

    Used by admin panel to define how to parse specific proforma templates.
    """
    # Привязываем автора
    mapping.created_by = current_user["id"]

    mapping_id = await mapping_repo.create_mapping(mapping)

    logger.info(
        "Mapping created",
        extra={
            "mapping_id": mapping_id,
            "template_name": mapping.template_name,
            "user_id": current_user["id"],
        },
    )

    return {
        "mapping_id": mapping_id,
        "status": "created",
        "message": f"Mapping template '{mapping.template_name}' created",
    }


@router.get(
    "/mappings",
    response_model=List[FieldMappingConfigSchema],
    summary="List field mappings",
)
async def list_mappings(
    active_only: bool = True,
    mapping_repo: MappingRepository = Depends(get_mapping_repo),
    current_user: dict = Depends(get_current_user),
):
    """List all field mapping templates."""
    mappings = await mapping_repo.list_mappings(active_only=active_only)
    return mappings


@router.get(
    "/mappings/{mapping_id}",
    response_model=FieldMappingConfigSchema,
    summary="Get mapping details",
)
async def get_mapping(
    mapping_id: str,
    mapping_repo: MappingRepository = Depends(get_mapping_repo),
    current_user: dict = Depends(get_current_user),
):
    """Get field mapping by ID."""
    mapping = await mapping_repo.get_mapping(mapping_id)

    if not mapping:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Mapping not found",
        )

    return mapping


@router.put(
    "/mappings/{mapping_id}",
    response_model=FieldMappingConfigSchema,
    summary="Update mapping",
)
async def update_mapping(
    mapping_id: str,
    mapping: FieldMappingConfigSchema,
    mapping_repo: MappingRepository = Depends(get_mapping_repo),
    current_user: dict = Depends(get_current_user),
):
    """Update field mapping configuration."""
    updated = await mapping_repo.update_mapping(mapping_id, mapping)

    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Mapping not found",
        )

    logger.info(
        "Mapping updated",
        extra={"mapping_id": mapping_id, "user_id": current_user["id"]},
    )

    return updated


@router.delete(
    "/mappings/{mapping_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete mapping",
)
async def delete_mapping(
    mapping_id: str,
    soft_delete: bool = True,
    mapping_repo: MappingRepository = Depends(get_mapping_repo),
    current_user: dict = Depends(get_current_user),
):
    """Delete or deactivate mapping."""
    if soft_delete:
        success = await mapping_repo.deactivate_mapping(mapping_id)
        action = "deactivate"
    else:
        success = await mapping_repo.delete_mapping(mapping_id)
        action = "delete"

    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Mapping not found",
        )

    logger.info(
        f"Mapping {action}d",
        extra={"mapping_id": mapping_id, "user_id": current_user["id"]},
    )

    return None


@router.post(
    "/mappings/{mapping_id}/test",
    summary="Test mapping on sample data",
)
async def test_mapping(
    mapping_id: str,
    sample_data: dict,
    mapping_repo: MappingRepository = Depends(get_mapping_repo),
    current_user: dict = Depends(get_current_user),
):
    """Test field mapping configuration on sample Excel data."""
    mapping = await mapping_repo.get_mapping(mapping_id)

    if not mapping:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Mapping not found",
        )

    from app.core.parsers.mapper import ProformaMapper

    mapper = ProformaMapper()

    try:
        trip_data, alerts, confidence = mapper.map_to_trip(
            parsed_data=sample_data,
            mapping_config=mapping.dict(),
        )

        return {
            "success": True,
            "trip_data": trip_data.dict(),
            "alerts": [a.dict() for a in alerts],
            "confidence": confidence,
        }

    except Exception as e:
        logger.error(
            f"Mapping test failed: {e}",
            extra={"mapping_id": mapping_id, "user_id": current_user["id"]},
            exc_info=True,
        )
        return {
            "success": False,
            "error": str(e),
        }



