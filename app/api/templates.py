"""
Template API endpoints for account charter system
"""

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query, Path, Body
from pydantic import ValidationError

from app.core.template_service import template_service
from pathlib import Path as PathLib
from app.core.models_templates import (
    AccountCharterTemplate, TemplateFilter, TemplateSummary,
    TemplateValidationResult, CreateBusinessFromTemplateRequest,
    CustomizationRequest, CountryCode, BusinessType
)
from app.core.models_simple import ApiResponse, PaginatedResponse
from app.core.models_sie import SIEFormatVersion

router = APIRouter()


@router.get("/debug/templates", response_model=ApiResponse)
async def debug_templates():
    """Debug endpoint to check template loading."""
    # Try to manually reload templates
    try:
        import json
        sample_file = template_service.templates_dir / "sample_templates.json"
        if sample_file.exists():
            with open(sample_file, 'r') as f:
                data = json.load(f)
                return ApiResponse(
                    success=True,
                    message="Manual template loading test",
                    data={
                        "template_dir": str(template_service.templates_dir),
                        "template_dir_exists": template_service.templates_dir.exists(),
                        "sample_file_path": str(sample_file),
                        "sample_file_exists": sample_file.exists(),
                        "cache_size": len(template_service._templates_cache),
                        "cache_keys": list(template_service._templates_cache.keys()),
                        "json_keys": list(data.keys()) if isinstance(data, dict) else str(type(data)),
                        "templates_count": len(data.get('templates', [])) if isinstance(data, dict) else 0,
                        "first_template_id": data.get('templates', [{}])[0].get('template_id') if data.get('templates') else None,
                        "working_dir": str(PathLib.cwd()),
                        "calculated_path": str(PathLib(__file__).parent.parent.parent.parent / "docs" / "templates")
                    }
                )
        else:
            return ApiResponse(
                success=False,
                message="Sample file not found",
                data={"path": str(sample_file)}
            )
    except Exception as e:
        return ApiResponse(
            success=False,
            message=f"Error loading templates: {str(e)}",
            data={
                "template_dir": str(template_service.templates_dir),
                "error": str(e)
            }
        )


@router.get("/templates", response_model=ApiResponse)
async def list_templates(
    country: Optional[CountryCode] = Query(None, description="Filter by country"),
    business_type: Optional[BusinessType] = Query(None, description="Filter by business type"),
    revenue_range: Optional[str] = Query(None, description="Filter by revenue range"),
    employee_count: Optional[str] = Query(None, description="Filter by employee count"),
    industry_focus: Optional[str] = Query(None, description="Filter by industry focus"),
    complexity_level: Optional[str] = Query(None, description="Filter by complexity level"),
    language: Optional[str] = Query(None, description="Filter by language"),
    tags: Optional[str] = Query(None, description="Filter by tags (comma-separated)"),
    is_active: bool = Query(True, description="Filter active templates only"),
    limit: int = Query(50, ge=1, le=1000, description="Maximum number of templates"),
    offset: int = Query(0, ge=0, description="Number of templates to skip")
):
    """
    List available account charter templates with optional filtering.

    Args:
        country: Optional country filter
        business_type: Optional business type filter
        revenue_range: Optional revenue range filter
        employee_count: Optional employee count filter
        industry_focus: Optional industry focus filter
        complexity_level: Optional complexity level filter
        language: Optional language filter
        tags: Optional tags filter (comma-separated)
        is_active: Filter active templates only
        limit: Maximum number of results
        offset: Number of results to skip

    Returns:
        Paginated list of template summaries
    """
    try:
        # Parse tags if provided
        tag_list = []
        if tags:
            tag_list = [tag.strip() for tag in tags.split(',') if tag.strip()]

        # Create filter
        filters = TemplateFilter(
            country=country,
            business_type=business_type,
            revenue_range=revenue_range,
            employee_count=employee_count,
            industry_focus=industry_focus,
            complexity_level=complexity_level,
            language=language,
            tags=tag_list,
            is_active=is_active
        )

        # Get templates
        templates = template_service.get_templates(filters)

        # Apply pagination
        total_count = len(templates)
        start_idx = offset
        end_idx = offset + limit
        paginated_templates = templates[start_idx:end_idx]

        has_more = end_idx < total_count

        return ApiResponse(
            success=True,
            message=f"Found {total_count} templates",
            data={
                "templates": [template.dict() for template in paginated_templates],
                "pagination": {
                    "total": total_count,
                    "limit": limit,
                    "offset": offset,
                    "has_more": has_more
                }
            }
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to list templates: {str(e)}")


@router.get("/templates/{template_id}", response_model=ApiResponse)
async def get_template(template_id: str = Path(..., description="Template identifier")):
    """
    Get specific template details.

    Args:
        template_id: Template identifier

    Returns:
        Template details
    """
    try:
        template = template_service.get_template(template_id)

        if not template:
            raise HTTPException(status_code=404, detail=f"Template '{template_id}' not found")

        return ApiResponse(
            success=True,
            message="Template retrieved successfully",
            data=template.dict()
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get template: {str(e)}")


@router.get("/templates/{template_id}/validate", response_model=ApiResponse)
async def validate_template(template_id: str = Path(..., description="Template identifier")):
    """
    Validate template for completeness and compliance.

    Args:
        template_id: Template identifier

    Returns:
        Template validation results
    """
    try:
        template = template_service.get_template(template_id)

        if not template:
            raise HTTPException(status_code=404, detail=f"Template '{template_id}' not found")

        validation = template_service.validate_template(template)

        return ApiResponse(
            success=True,
            message="Template validation completed",
            data=validation.dict()
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to validate template: {str(e)}")


@router.post("/businesses/create-from-template", response_model=ApiResponse)
async def create_business_from_template(request: CreateBusinessFromTemplateRequest):
    """
    Create business structure from template.

    Args:
        request: Business creation request

    Returns:
        Created business structure
    """
    try:
        result = template_service.create_business_from_template(request)

        if not result.success:
            raise HTTPException(status_code=400, detail=result.errors)

        return result

    except ValidationError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create business from template: {str(e)}")


@router.post("/templates/{template_id}/customize", response_model=ApiResponse)
async def customize_template(
    template_id: str = Path(..., description="Template identifier"),
    customization_request: CustomizationRequest = Body(...)
):
    """
    Customize existing template.

    Args:
        template_id: Template identifier
        customization_request: Customization parameters

    Returns:
        Customized template
    """
    try:
        # Set template ID in request
        customization_request.template_id = template_id

        result = template_service.customize_template(customization_request)

        if not result.success:
            raise HTTPException(status_code=400, detail=result.errors)

        return result

    except ValidationError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to customize template: {str(e)}")


@router.get("/templates/recommendations", response_model=ApiResponse)
async def get_template_recommendations(
    country: CountryCode = Query(..., description="Business country"),
    business_type: BusinessType = Query(..., description="Type of business"),
    revenue_range: Optional[str] = Query(None, description="Revenue range"),
    employee_count: Optional[str] = Query(None, description="Employee count"),
    limit: int = Query(5, ge=1, le=20, description="Maximum number of recommendations")
):
    """
    Get template recommendations based on business profile.

    Args:
        country: Business country
        business_type: Type of business
        revenue_range: Revenue range (optional)
        employee_count: Employee count (optional)
        limit: Maximum number of recommendations

    Returns:
        List of recommended templates
    """
    try:
        recommendations = template_service.get_template_recommendations(
            country=country,
            business_type=business_type,
            revenue_range=revenue_range,
            employee_count=employee_count
        )

        # Limit results
        recommendations = recommendations[:limit]

        return ApiResponse(
            success=True,
            message=f"Found {len(recommendations)} recommended templates",
            data={
                "recommendations": [template.dict() for template in recommendations],
                "profile": {
                    "country": country,
                    "business_type": business_type,
                    "revenue_range": revenue_range,
                    "employee_count": employee_count
                }
            }
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get template recommendations: {str(e)}")


@router.get("/countries/supported")
async def get_supported_countries():
    """
    Get list of supported countries for templates.

    Returns:
        List of supported countries
    """
    countries = [
        {"code": "SE", "name": "Sweden", "currency": "SEK", "language": "Swedish"},
        {"code": "DK", "name": "Denmark", "currency": "DKK", "language": "Danish"},
        {"code": "DE", "name": "Germany", "currency": "EUR", "language": "German"},
        {"code": "NL", "name": "Netherlands", "currency": "EUR", "language": "Dutch"},
        {"code": "FR", "name": "France", "currency": "EUR", "language": "French"},
        {"code": "UK", "name": "United Kingdom", "currency": "GBP", "language": "English"}
    ]

    return ApiResponse(
        success=True,
        message="Supported countries retrieved",
        data=countries
    )


@router.get("/business-types/supported")
async def get_supported_business_types():
    """
    Get list of supported business types for templates.

    Returns:
        List of supported business types
    """
    business_types = [
        {"type": "freelancer", "name": "Freelancer/Solopreneur", "description": "Individual contractors and consultants"},
        {"type": "small_business", "name": "Small Business", "description": "Businesses with 1-10 employees"},
        {"type": "medium_business", "name": "Medium Business", "description": "Businesses with 11-50 employees"},
        {"type": "e_commerce", "name": "E-commerce", "description": "Online retail and digital commerce"},
        {"type": "saas", "name": "SaaS/Software", "description": "Software as a Service companies"},
        {"type": "consulting", "name": "Consulting Services", "description": "Professional consulting firms"},
        {"type": "digital_agency", "name": "Digital Agency", "description": "Marketing and digital services"},
        {"type": "manufacturing", "name": "Manufacturing", "description": "Production and manufacturing companies"},
        {"type": "non_profit", "name": "Non-Profit", "description": "Non-profit organizations"}
    ]

    return ApiResponse(
        success=True,
        message="Supported business types retrieved",
        data=business_types
    )


@router.get("/complexity-levels/supported")
async def get_complexity_levels():
    """
    Get available template complexity levels.

    Returns:
        List of complexity levels
    """
    levels = [
        {"level": "basic", "name": "Basic", "description": "Simple chart of accounts for small businesses"},
        {"level": "intermediate", "name": "Intermediate", "description": "Detailed chart of accounts for growing businesses"},
        {"level": "advanced", "name": "Advanced", "description": "Comprehensive chart of accounts for complex businesses"},
        {"level": "enterprise", "name": "Enterprise", "description": "Full-featured chart of accounts for large organizations"}
    ]

    return ApiResponse(
        success=True,
        message="Complexity levels retrieved",
        data=levels
    )


@router.post("/templates/validate-custom", response_model=ApiResponse)
async def validate_custom_template(
    template: AccountCharterTemplate = Body(...)
):
    """
    Validate custom template before submission.

    Args:
        template: Custom template to validate

    Returns:
        Validation results
    """
    try:
        validation = template_service.validate_template(template)

        status_code = 200 if validation.is_valid else 400

        return ApiResponse(
            success=validation.is_valid,
            message="Template validation completed" if validation.is_valid else "Template validation failed",
            data=validation.dict()
        )

    except ValidationError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to validate custom template: {str(e)}")


@router.get("/templates/{template_id}/preview")
async def preview_template(
    template_id: str = Path(..., description="Template identifier"),
    format: str = Query("summary", description="Preview format: summary, accounts, full")
):
    """
    Get template preview in different formats.

    Args:
        template_id: Template identifier
        format: Preview format

    Returns:
        Template preview
    """
    try:
        template = template_service.get_template(template_id)

        if not template:
            raise HTTPException(status_code=404, detail=f"Template '{template_id}' not found")

        if format == "summary":
            preview_data = {
                "template_id": template.template_id,
                "name": template.name,
                "description": template.description,
                "country": template.country,
                "business_type": template.business_type,
                "complexity_level": template.complexity_level,
                "account_count": len(template.accounts),
                "estimated_setup_time_minutes": template.estimated_setup_time_minutes,
                "tags": template.tags,
                "version": template.version
            }
        elif format == "accounts":
            preview_data = {
                "template_id": template.template_id,
                "name": template.name,
                "accounts": [
                    {
                        "account_id": acc.account_id,
                        "name": acc.name,
                        "account_type": acc.account_type,
                        "account_subtype": acc.account_subtype,
                        "currency": acc.currency,
                        "description": acc.description
                    }
                    for acc in template.accounts
                ]
            }
        elif format == "full":
            preview_data = template.dict()
        else:
            raise HTTPException(status_code=400, detail=f"Invalid format: {format}")

        return ApiResponse(
            success=True,
            message=f"Template preview generated in {format} format",
            data=preview_data
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate template preview: {str(e)}")


@router.post("/templates/{template_id}/export/sie", response_model=ApiResponse)
async def export_template_to_sie(
    template_id: str = Path(..., description="Template identifier"),
    format_version: SIEFormatVersion = Query(SIEFormatVersion.SIE5, description="SIE format version"),
    company_name: str = Query("Demo Company", description="Company name for export"),
    opening_balances: Optional[Dict[str, float]] = Body(None, description="Opening balances by account ID")
):
    """
    Export template to SIE format.

    Args:
        template_id: Template identifier
        format_version: SIE format version (SIE4 or SIE5)
        company_name: Company name for the export
        opening_balances: Optional opening balances by account ID

    Returns:
        SIE export data
    """
    try:
        # Convert opening balances to Decimal if provided
        decimal_balances = None
        if opening_balances:
            from decimal import Decimal
            decimal_balances = {
                account_id: Decimal(str(balance))
                for account_id, balance in opening_balances.items()
            }

        result = template_service.export_template_to_sie(
            template_id=template_id,
            format_version=format_version,
            company_name=company_name,
            opening_balances=decimal_balances
        )

        if not result.success:
            raise HTTPException(status_code=400, detail=result.errors)

        return result

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to export template to SIE: {str(e)}")


@router.post("/businesses/export/sie", response_model=ApiResponse)
async def export_business_to_sie(
    business_structure: Dict[str, Any] = Body(..., description="Business structure data"),
    format_version: SIEFormatVersion = Query(SIEFormatVersion.SIE5, description="SIE format version")
):
    """
    Export business structure to SIE format.

    Args:
        business_structure: Business structure data
        format_version: SIE format version

    Returns:
        SIE export data
    """
    try:
        result = template_service.export_business_to_sie(
            business_structure=business_structure,
            format_version=format_version
        )

        if not result.success:
            raise HTTPException(status_code=400, detail=result.errors)

        return result

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to export business to SIE: {str(e)}")


@router.get("/templates/{template_id}/validate/sie", response_model=ApiResponse)
async def validate_template_sie_compatibility(
    template_id: str = Path(..., description="Template identifier")
):
    """
    Validate template for SIE compatibility.

    Args:
        template_id: Template identifier

    Returns:
        SIE compatibility validation result
    """
    try:
        template = template_service.get_template(template_id)

        if not template:
            raise HTTPException(status_code=404, detail=f"Template '{template_id}' not found")

        result = template_service.validate_sie_compatibility(template)
        return result

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to validate SIE compatibility: {str(e)}")


@router.get("/templates/sie/recommendations", response_model=ApiResponse)
async def get_sie_template_recommendations():
    """
    Get SIE-recommended templates for Swedish market.

    Returns:
        List of SIE-compatible templates
    """
    try:
        from app.core.models_templates import CountryCode

        recommendations = template_service.get_sie_template_recommendations(CountryCode.SWEDEN)

        return ApiResponse(
            success=True,
            message=f"Found {len(recommendations)} SIE-compatible templates",
            data={
                "recommendations": [template.dict() for template in recommendations],
                "market": "Swedish",
                "format_standard": "SIE (Standard Import Export)",
                "supported_versions": [SIEFormatVersion.SIE4.value, SIEFormatVersion.SIE5.value]
            }
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get SIE template recommendations: {str(e)}")


@router.get("/sie/formats", response_model=ApiResponse)
async def get_sie_format_info():
    """
    Get information about supported SIE formats.

    Returns:
        SIE format information
    """
    try:
        formats = [
            {
                "version": "SIE4",
                "name": "SIE 4",
                "format": "Text",
                "description": "Text-based format, widely compatible with older Swedish accounting systems",
                "advantages": [
                    "Simple text format",
                    "Human readable",
                    "Broad compatibility with Swedish systems",
                    "Smaller file sizes"
                ],
                "use_cases": [
                    "Data import to legacy systems",
                    "Manual review and editing",
                    "Integration with older accounting software"
                ]
            },
            {
                "version": "SIE5",
                "name": "SIE 5",
                "format": "XML",
                "description": "XML-based format, modern and extensible",
                "advantages": [
                    "Better data validation",
                    "More comprehensive data model",
                    "Extensible structure",
                    "Better support for international features"
                ],
                "use_cases": [
                    "Modern accounting systems",
                    "Web-based integrations",
                    "Complex financial data exchange",
                    "International compliance"
                ]
            }
        ]

        return ApiResponse(
            success=True,
            message="SIE format information retrieved",
            data={
                "formats": formats,
                "default_format": SIEFormatVersion.SIE5.value,
                "standard_info": {
                    "name": "SIE (Standard Import Export)",
                    "description": "Swedish national standard for accounting data exchange",
                    "maintained_by": "SIE-format Group (Swedish accounting software vendors)",
                    "official_website": "https://sie-format.se/",
                    "primary_market": "Sweden",
                    "advantages_over_xbrl": [
                        "More compact (20x smaller than XBRL)",
                        "Simpler structure for accounting data",
                        "Swedish market specific",
                        "Widely adopted in Swedish accounting ecosystem"
                    ]
                }
            }
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get SIE format info: {str(e)}")


@router.get("/sie/account-types", response_model=ApiResponse)
async def get_sie_account_types():
    """
    Get SIE account type information.

    Returns:
        SIE account types and their mappings
    """
    try:
        account_types = [
            {
                "sie_type": "T",
                "name": "Tillgångar (Assets)",
                "okfibi_type": "asset",
                "account_range": "1000-1999",
                "description": "Company assets including cash, accounts receivable, inventory, and fixed assets"
            },
            {
                "sie_type": "S",
                "name": "Skulder (Liabilities)",
                "okfibi_type": "liability",
                "account_range": "2000-2999",
                "description": "Company liabilities including accounts payable, loans, and tax obligations"
            },
            {
                "sie_type": "E",
                "name": "Eget kapital (Equity)",
                "okfibi_type": "equity",
                "account_range": "3000-3999",
                "description": "Owner's equity including share capital and retained earnings"
            },
            {
                "sie_type": "I",
                "name": "Intäkter (Income/Revenue)",
                "okfobi_type": "revenue",
                "account_range": "4000-5999",
                "description": "Revenue and other income sources"
            },
            {
                "sie_type": "K",
                "name": "Kostnader (Expenses)",
                "okfobi_type": "expense",
                "account_range": "6000-8999",
                "description": "Operating expenses, costs, and other expenditures"
            }
        ]

        return ApiResponse(
            success=True,
            message="SIE account types retrieved",
            data={
                "account_types": account_types,
                "note": "SIE uses Swedish account types with 4-digit account numbers following BAS standards"
            }
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get SIE account types: {str(e)}")