"""
Template service for account charter management
"""

import json
import logging
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import List, Optional, Dict, Any

from app.core.models_templates import (
    AccountCharterTemplate, TemplateFilter, TemplateSummary,
    TemplateValidationResult, CreateBusinessFromTemplateRequest,
    CustomizationRequest, TemplateAccount, CountryCode, BusinessType
)
from app.core.models_simple import ApiResponse
from app.core.models_sie import (
    SIEDocument, SIEAccount, SIEBalance, SIEFileInfo, SIEFormatVersion,
    SIEExporter, SIEAccountMapper
)

logger = logging.getLogger(__name__)


class TemplateService:
    """Service for managing account charter templates."""

    def __init__(self, templates_dir: Optional[Path] = None):
        """Initialize template service."""
        self.templates_dir = templates_dir or Path(__file__).parent.parent.parent.parent / "docs" / "templates"
        self._templates_cache: Dict[str, AccountCharterTemplate] = {}
        self._load_templates()

    def _load_templates(self):
        """Load templates from file system."""
        try:
            # Load sample templates
            sample_templates_file = self.templates_dir / "sample_templates.json"
            logger.info(f"Loading templates from: {sample_templates_file}")
            logger.info(f"Templates directory exists: {self.templates_dir.exists()}")
            logger.info(f"Sample templates file exists: {sample_templates_file.exists()}")

            if sample_templates_file.exists():
                with open(sample_templates_file, 'r', encoding='utf-8') as f:
                    templates_data = json.load(f)

                logger.info(f"Loaded JSON data with {len(templates_data)} top-level keys")
                if 'templates' in templates_data:
                    logger.info(f"Found {len(templates_data['templates'])} templates in JSON")

                for template_data in templates_data.get('templates', []):
                    template = AccountCharterTemplate(**template_data)
                    self._templates_cache[template.template_id] = template
                    logger.info(f"Loaded template: {template.template_id}")

                logger.info(f"Successfully loaded {len(self._templates_cache)} templates")
            else:
                logger.warning(f"Sample templates file not found: {sample_templates_file}")

        except Exception as e:
            logger.error(f"Failed to load templates: {str(e)}", exc_info=True)

    def get_templates(self, filters: Optional[TemplateFilter] = None) -> List[TemplateSummary]:
        """
        Get list of templates with optional filtering.

        Args:
            filters: Optional filter parameters

        Returns:
            List of template summaries
        """
        templates = list(self._templates_cache.values())

        # Apply filters
        if filters:
            if filters.country:
                templates = [t for t in templates if t.country == filters.country]
            if filters.business_type:
                templates = [t for t in templates if t.business_type == filters.business_type]
            if filters.revenue_range:
                templates = [t for t in templates if t.revenue_range == filters.revenue_range]
            if filters.employee_count:
                templates = [t for t in templates if t.employee_count == filters.employee_count]
            if filters.industry_focus:
                templates = [t for t in templates if t.industry_focus == filters.industry_focus]
            if filters.complexity_level:
                templates = [t for t in templates if t.complexity_level == filters.complexity_level]
            if filters.language:
                templates = [t for t in templates if t.language == filters.language]
            if filters.tags:
                templates = [t for t in templates if any(tag in t.tags for tag in filters.tags)]
            if not filters.is_active:
                templates = [t for t in templates if t.is_active]

        # Convert to summaries
        summaries = []
        for template in templates:
            summary = TemplateSummary(
                template_id=template.template_id,
                name=template.name,
                description=template.description,
                country=template.country,
                business_type=template.business_type,
                complexity_level=template.complexity_level,
                estimated_setup_time_minutes=template.estimated_setup_time_minutes,
                account_count=len(template.accounts),
                is_active=template.is_active,
                created_date=template.created_date,
                version=template.version,
                tags=template.tags
            )
            summaries.append(summary)

        return summaries

    def get_template(self, template_id: str) -> Optional[AccountCharterTemplate]:
        """
        Get specific template by ID.

        Args:
            template_id: Template identifier

        Returns:
            Template if found, None otherwise
        """
        return self._templates_cache.get(template_id)

    def create_business_from_template(self, request: CreateBusinessFromTemplateRequest) -> ApiResponse:
        """
        Create business from template.

        Args:
            request: Business creation request

        Returns:
            API response with created business details
        """
        try:
            template = self.get_template(request.template_id)
            if not template:
                return ApiResponse(
                    success=False,
                    message="Template not found",
                    errors=[f"Template '{request.template_id}' does not exist"]
                )

            # Process template accounts
            accounts_to_create = []
            for account_template in template.accounts:
                if account_template.account_id not in request.exclude_accounts:
                    # Create account with business-specific overrides
                    account_dict = account_template.dict()
                    if request.currency and account_dict['currency'] == 'USD':
                        account_dict['currency'] = request.currency
                    accounts_to_create.append(account_dict)

            # Add custom accounts
            for custom_account in request.custom_accounts:
                accounts_to_create.append(custom_account.dict())

            # Generate business structure
            business_structure = {
                'business_name': request.business_name,
                'business_registration_number': request.business_registration_number,
                'tax_registration_number': request.tax_registration_number,
                'currency': request.currency or template.accounts[0].currency if template.accounts else 'USD',
                'fiscal_year_end': request.fiscal_year_end,
                'start_date': request.start_date.isoformat(),
                'template_used': request.template_id,
                'accounts': accounts_to_create,
                'tax_config': template.tax_config.dict(),
                'compliance_config': template.compliance_config.dict(),
                'workflow_config': template.workflow_config.dict(),
                'reporting_config': template.reporting_config.dict(),
                'created_at': datetime.now().isoformat()
            }

            return ApiResponse(
                success=True,
                message="Business structure created successfully from template",
                data=business_structure
            )

        except Exception as e:
            logger.error(f"Failed to create business from template: {str(e)}")
            return ApiResponse(
                success=False,
                message="Failed to create business from template",
                errors=[str(e)]
            )

    def validate_template(self, template: AccountCharterTemplate) -> TemplateValidationResult:
        """
        Validate template for completeness and compliance.

        Args:
            template: Template to validate

        Returns:
            Validation result with errors, warnings, and scores
        """
        errors = []
        warnings = []

        # Basic structure validation
        if not template.accounts:
            errors.append("Template must have at least one account")

        if not template.template_id:
            errors.append("Template must have an ID")

        # Account structure validation
        account_ids = [account.account_id for account in template.accounts]
        duplicate_ids = [aid for aid in set(account_ids) if account_ids.count(aid) > 1]
        if duplicate_ids:
            errors.append(f"Duplicate account IDs found: {duplicate_ids}")

        # Required account types validation
        account_types = set(account.account_type for account in template.accounts)
        required_types = ['asset', 'liability', 'equity', 'revenue', 'expense']
        missing_types = [atype for atype in required_types if atype not in account_types]
        if missing_types:
            warnings.append(f"Missing recommended account types: {missing_types}")

        # Parent account validation
        for account in template.accounts:
            if account.parent_account_id and account.parent_account_id not in account_ids:
                errors.append(f"Account '{account.account_id}' references non-existent parent '{account.parent_account_id}'")

        # Compliance score calculation
        compliance_score = Decimal('100.0')
        if errors:
            compliance_score -= Decimal('20.0') * len(errors)
        if warnings:
            compliance_score -= Decimal('5.0') * len(warnings)
        compliance_score = max(Decimal('0.0'), min(Decimal('100.0'), compliance_score))

        # Completeness score calculation
        completeness_score = Decimal('0.0')
        if template.accounts:
            completeness_score += Decimal('20.0')
        if template.tax_config:
            completeness_score += Decimal('20.0')
        if template.compliance_config:
            completeness_score += Decimal('20.0')
        if template.workflow_config:
            completeness_score += Decimal('20.0')
        if template.reporting_config:
            completeness_score += Decimal('20.0')

        return TemplateValidationResult(
            is_valid=len(errors) == 0,
            errors=errors,
            warnings=warnings,
            compliance_score=compliance_score,
            completeness_score=completeness_score
        )

    def customize_template(self, request: CustomizationRequest) -> ApiResponse:
        """
        Customize existing template.

        Args:
            request: Customization request

        Returns:
            API response with customized template
        """
        try:
            base_template = self.get_template(request.template_id)
            if not base_template:
                return ApiResponse(
                    success=False,
                    message="Template not found",
                    errors=[f"Template '{request.template_id}' does not exist"]
                )

            # Create deep copy of template
            template_dict = base_template.dict()

            # Update basic fields
            if request.name:
                template_dict['name'] = request.name
            if request.description:
                template_dict['description'] = request.description

            # Update template ID for customization
            template_dict['template_id'] = f"{base_template.template_id}_custom_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            template_dict['version'] = f"{base_template.version}.custom"

            # Handle account modifications
            existing_accounts = {acc['account_id']: acc for acc in template_dict['accounts']}

            # Remove specified accounts
            for account_id in request.remove_accounts:
                if account_id in existing_accounts:
                    del template_dict['accounts'][[acc['account_id'] for acc in template_dict['accounts']].index(account_id)]

            # Add new accounts
            for new_account in request.add_accounts:
                template_dict['accounts'].append(new_account.dict())

            # Modify existing accounts
            for modification in request.modify_accounts:
                account_id = modification.get('account_id')
                if account_id in existing_accounts:
                    # Find and update the account
                    for i, account in enumerate(template_dict['accounts']):
                        if account['account_id'] == account_id:
                            template_dict['accounts'][i].update(modification)
                            break

            # Update tax rates if provided
            if request.custom_tax_rates:
                for category, rate in request.custom_tax_rates.items():
                    if category in template_dict['tax_config']['vat_rates']:
                        template_dict['tax_config']['vat_rates'][category] = float(rate)

            # Add custom workflows
            for workflow in request.custom_workflows:
                template_dict['workflow_config']['automation_rules'].append(workflow)

            # Create customized template
            customized_template = AccountCharterTemplate(**template_dict)

            # Validate the customized template
            validation = self.validate_template(customized_template)
            if not validation.is_valid:
                return ApiResponse(
                    success=False,
                    message="Template customization failed validation",
                    errors=validation.errors
                )

            return ApiResponse(
                success=True,
                message="Template customized successfully",
                data={
                    'template': customized_template.dict(),
                    'validation': validation.dict()
                }
            )

        except Exception as e:
            logger.error(f"Failed to customize template: {str(e)}")
            return ApiResponse(
                success=False,
                message="Failed to customize template",
                errors=[str(e)]
            )

    def get_template_recommendations(self,
                                   country: CountryCode,
                                   business_type: BusinessType,
                                   revenue_range: Optional[str] = None,
                                   employee_count: Optional[str] = None) -> List[TemplateSummary]:
        """
        Get template recommendations based on business profile.

        Args:
            country: Business country
            business_type: Type of business
            revenue_range: Revenue range (optional)
            employee_count: Employee count (optional)

        Returns:
            List of recommended templates
        """
        filters = TemplateFilter(
            country=country,
            business_type=business_type,
            revenue_range=revenue_range,
            employee_count=employee_count,
            is_active=True
        )

        templates = self.get_templates(filters)

        # Score and sort by relevance
        scored_templates = []
        for template in templates:
            score = 0
            if template.country == country:
                score += 40
            if template.business_type == business_type:
                score += 30
            if template.revenue_range == revenue_range:
                score += 15
            if template.employee_count == employee_count:
                score += 15

            scored_templates.append((template, score))

        # Sort by score (descending)
        scored_templates.sort(key=lambda x: x[1], reverse=True)

        return [template for template, score in scored_templates if score > 0]

    def export_template_to_sie(self, template_id: str,
                              format_version: SIEFormatVersion = SIEFormatVersion.SIE5,
                              company_name: str = "Demo Company",
                              opening_balances: Optional[Dict[str, Decimal]] = None) -> ApiResponse:
        """
        Export template to SIE format.

        Args:
            template_id: Template identifier
            format_version: SIE format version (SIE4 or SIE5)
            company_name: Company name for the export
            opening_balances: Optional account opening balances

        Returns:
            SIE export data
        """
        try:
            template = self.get_template(template_id)
            if not template:
                return ApiResponse(
                    success=False,
                    message="Template not found",
                    errors=[f"Template '{template_id}' does not exist"]
                )

            # Generate Swedish account numbers
            account_mapping = SIEAccountMapper.generate_swedish_account_numbers(template.accounts)

            # Convert template accounts to SIE accounts
            sie_accounts = []
            for account in template.accounts:
                sie_account = SIEAccountMapper.map_to_sie_account(
                    account,
                    account_mapping[account.account_id]
                )
                sie_accounts.append(sie_account)

            # Create opening balances if provided
            sie_opening_balances = None
            if opening_balances:
                sie_opening_balances = []
                for account_id, balance in opening_balances.items():
                    if account_id in account_mapping:
                        sie_balance = SIEBalance(
                            account_number=account_mapping[account_id],
                            balance=balance
                        )
                        sie_opening_balances.append(sie_balance)

            # Create SIE document
            file_info = SIEFileInfo(
                company_name=company_name,
                format_version=format_version,
                financial_year_start=date.today().replace(month=1, day=1),
                financial_year_end=date.today().replace(month=12, day=31)
            )

            sie_document = SIEDocument(
                file_info=file_info,
                accounts=sie_accounts,
                opening_balances=sie_opening_balances
            )

            # Export to requested format
            if format_version == SIEFormatVersion.SIE5:
                sie_content = SIEExporter.export_to_sie5(sie_document)
            else:
                sie_content = SIEExporter.export_to_sie4(sie_document)

            return ApiResponse(
                success=True,
                message=f"Template exported to {format_version.value} format",
                data={
                    "sie_content": sie_content,
                    "format_version": format_version.value,
                    "account_mapping": account_mapping,
                    "template_name": template.name,
                    "company_name": company_name,
                    "export_date": datetime.now().isoformat()
                }
            )

        except Exception as e:
            logger.error(f"Failed to export template to SIE: {str(e)}")
            return ApiResponse(
                success=False,
                message="Failed to export template to SIE",
                errors=[str(e)]
            )

    def export_business_to_sie(self, business_structure: Dict[str, Any],
                             format_version: SIEFormatVersion = SIEFormatVersion.SIE5) -> ApiResponse:
        """
        Export business structure to SIE format.

        Args:
            business_structure: Business structure data
            format_version: SIE format version

        Returns:
            SIE export data
        """
        try:
            company_name = business_structure.get('business_name', 'Unknown Company')
            accounts_data = business_structure.get('accounts', [])

            # Convert business accounts to template accounts for processing
            template_accounts = []
            for account_data in accounts_data:
                template_account = TemplateAccount(**account_data)
                template_accounts.append(template_account)

            # Generate Swedish account numbers
            account_mapping = SIEAccountMapper.generate_swedish_account_numbers(template_accounts)

            # Convert to SIE accounts
            sie_accounts = []
            for account in template_accounts:
                sie_account = SIEAccountMapper.map_to_sie_account(
                    account,
                    account_mapping[account.account_id]
                )
                sie_accounts.append(sie_account)

            # Create SIE document
            file_info = SIEFileInfo(
                company_name=company_name,
                org_number=business_structure.get('business_registration_number'),
                format_version=format_version,
                financial_year_start=date.today().replace(month=1, day=1),
                financial_year_end=date.today().replace(month=12, day=31),
                currency=business_structure.get('currency', 'SEK')
            )

            sie_document = SIEDocument(
                file_info=file_info,
                accounts=sie_accounts
            )

            # Export to requested format
            if format_version == SIEFormatVersion.SIE5:
                sie_content = SIEExporter.export_to_sie5(sie_document)
            else:
                sie_content = SIEExporter.export_to_sie4(sie_document)

            return ApiResponse(
                success=True,
                message=f"Business exported to {format_version.value} format",
                data={
                    "sie_content": sie_content,
                    "format_version": format_version.value,
                    "account_mapping": account_mapping,
                    "company_name": company_name,
                    "export_date": datetime.now().isoformat()
                }
            )

        except Exception as e:
            logger.error(f"Failed to export business to SIE: {str(e)}")
            return ApiResponse(
                success=False,
                message="Failed to export business to SIE",
                errors=[str(e)]
            )

    def get_sie_template_recommendations(self, country: CountryCode) -> List[TemplateSummary]:
        """
        Get SIE-recommended templates for Swedish market.

        Args:
            country: Country code (should be SE for SIE)

        Returns:
            List of SIE-compatible templates
        """
        if country != CountryCode.SWEDEN:
            return []

        filters = TemplateFilter(
            country=CountryCode.SWEDEN,
            is_active=True
        )

        templates = self.get_templates(filters)

        # Prioritize templates that would work well with SIE format
        sie_compatible_templates = []
        for template in templates:
            score = 0

            # Check if template has Swedish-focused tags
            if any(tag in template.tags for tag in ['swedish', 'sie', 'bas', 'scandinavian']):
                score += 50

            # Check if it's a Swedish template
            if template.country == CountryCode.SWEDEN:
                score += 30

            # Check if description mentions SIE or Swedish accounting
            description_lower = template.description.lower()
            if any(keyword in description_lower for keyword in ['swedish', 'sie', 'bas', 'k2', 'k3']):
                score += 20

            if score > 0:
                sie_compatible_templates.append((template, score))

        # Sort by score
        sie_compatible_templates.sort(key=lambda x: x[1], reverse=True)

        return [template for template, score in sie_compatible_templates]

    def validate_sie_compatibility(self, template: AccountCharterTemplate) -> ApiResponse:
        """
        Validate template for SIE compatibility.

        Args:
            template: Template to validate

        Returns:
            SIE compatibility validation result
        """
        try:
            errors = []
            warnings = []

            # Basic structure validation
            if not template.accounts:
                errors.append("Template must have accounts for SIE export")

            # Account count validation
            if len(template.accounts) < 5:
                warnings.append("Template has very few accounts for comprehensive SIE export")

            # Account type coverage
            account_types = set(account.account_type.value for account in template.accounts)
            required_types = ['asset', 'liability', 'equity', 'revenue', 'expense']
            missing_types = [atype for atype in required_types if atype not in account_types]

            if missing_types:
                warnings.append(f"Missing recommended account types for SIE: {missing_types}")

            # Swedish market compatibility
            if template.country != CountryCode.SWEDEN:
                warnings.append("Template not specifically designed for Swedish market")

            # Check for SIE-relevant tags
            sie_tags = ['swedish', 'sie', 'bas', 'k2', 'k3']
            has_sie_tags = any(tag in template.tags for tag in sie_tags)
            if not has_sie_tags:
                warnings.append("Template doesn't have SIE-related tags")

            # Calculate compatibility score
            compatibility_score = 100.0
            compatibility_score -= len(errors) * 25.0
            compatibility_score -= len(warnings) * 5.0
            compatibility_score = max(0.0, compatibility_score)

            # Generate recommendations
            recommendations = []
            if missing_types:
                recommendations.append(f"Add accounts for missing types: {', '.join(missing_types)}")
            if not has_sie_tags:
                recommendations.append(f"Add relevant tags: {', '.join(sie_tags)}")
            if template.country != CountryCode.SWEDEN:
                recommendations.append("Consider creating a Swedish-specific version of this template")

            return ApiResponse(
                success=len(errors) == 0,
                message="SIE compatibility validation completed",
                data={
                    "is_compatible": len(errors) == 0,
                    "compatibility_score": compatibility_score,
                    "errors": errors,
                    "warnings": warnings,
                    "recommendations": recommendations,
                    "template_id": template.template_id,
                    "account_count": len(template.accounts),
                    "account_types": list(account_types)
                }
            )

        except Exception as e:
            logger.error(f"Failed to validate SIE compatibility: {str(e)}")
            return ApiResponse(
                success=False,
                message="Failed to validate SIE compatibility",
                errors=[str(e)]
            )


# Global template service instance
template_service = TemplateService()