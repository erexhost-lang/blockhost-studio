"""UI Blueprint Planner and Intent Decomposer for Blockhost Studio.

Analyzes user prompts to identify app archetype, theme palette, and the
preinstalled components (shadcn/ui + Magic UI) the build should compose from,
before generation begins.
"""

from __future__ import annotations
import re
from pydantic import BaseModel, Field


class UIBlueprint(BaseModel):
    is_new_or_major_feature: bool = True
    app_type: str = "custom"
    theme_palette: str = "midnight_violet"
    recipe: str = ""
    components: list[str] = Field(default_factory=list)
    image_category: str = ""

    def get_context_summary(self) -> str:
        """Returns a formatted prompt injection summarizing the formulated blueprint."""
        if not self.is_new_or_major_feature:
            return ""

        lines = [
            "### 📐 Architectural UI Blueprint",
            f"- **App Type:** {self.app_type.replace('_', ' ').title()}",
            f"- **Theme:** call `apply_theme_preset('{self.theme_palette}')` FIRST, then build on the themed tokens",
            f"- **Compose from:** {', '.join(self.components)} (all preinstalled — import, don't reimplement)",
        ]
        if self.recipe:
            lines.append(
                f"- **Recipe:** call `lookup_design_snippet('recipe', '{self.recipe}')` for the composition outline"
            )
        if self.image_category:
            lines.append(
                f"- **Visual Assets:** call `lookup_design_snippet('image', '{self.image_category}')` for verified Unsplash CDN URLs (never invent fake local paths like `/shoes.jpg`)"
            )
        lines.append(
            "\n*Instruction: Compose the preinstalled components into `src/components/` and wire them up in `src/App.tsx`, adapting content and mock data to the user's domain.*"
        )
        return "\n".join(lines)


_MINOR_EDIT_PATTERNS = [
    r"^(change|fix|update|tweak|replace|remove|delete|make)\s+(the\s+)?(color|text|title|label|font|button|icon|typo)",
    r"^(make\s+it\s+(red|blue|green|darker|lighter|larger|smaller))",
    r"^(add\s+a\s+(button|link|icon|text|paragraph))",
]


def formulate_blueprint(prompt: str) -> UIBlueprint:
    """Analyze the user's request and formulate a structured UI Blueprint."""
    text = prompt.strip().lower()

    # 1. Check if this is a minor surgical edit
    for pattern in _MINOR_EDIT_PATTERNS:
        if re.search(pattern, text):
            return UIBlueprint(is_new_or_major_feature=False, app_type="minor_edit")

    # E-commerce / Mall / Marketplace / Retail / Store / Food / Restaurant / Grocery / Mart
    if any(k in text for k in ["mall", "shop", "store", "ecommerce", "e-commerce", "market", "retail", "product", "deal", "cart", "catalog", "food", "restaurant", "grocery", "mart", "cafe"]):
        is_food = any(k in text for k in ["food", "restaurant", "grocery", "mart", "cafe", "veggie", "fruit", "bakery", "meal"])
        return UIBlueprint(
            is_new_or_major_feature=True,
            app_type="ecommerce_mall",
            theme_palette="ember_sunset",
            recipe="hero_landing",
            image_category="food_grocery" if is_food else "ecommerce",
            components=[
                "Card", "Button", "Badge", "Input", "Tabs", "Dialog",
                "Marquee", "ShimmerButton", "BorderBeam", "NumberTicker", "BentoGrid", "BlurFade"
            ],
        )

    # Pricing / Subscription pages
    if any(k in text for k in ["pricing", "plan", "tiers", "subscription", "billing", "checkout"]):
        return UIBlueprint(
            is_new_or_major_feature=True,
            app_type="pricing_page",
            theme_palette="midnight_violet",
            recipe="pricing_tiers",
            image_category="avatars",
            components=["Card", "Button", "Badge", "ShimmerButton", "AnimatedGradientText", "Switch", "BlurFade"],
        )

    # Auth / Login / Register pages
    if any(k in text for k in ["login", "signin", "sign-in", "signup", "sign-up", "register", "auth", "credential"]):
        return UIBlueprint(
            is_new_or_major_feature=True,
            app_type="auth_page",
            theme_palette="ocean_blue",
            recipe="auth_card",
            components=["Card", "Input", "Label", "Button", "Separator", "BlurFade"],
        )

    # Dashboard / CRM / Admin / Management apps
    if any(k in text for k in ["dashboard", "admin", "analytics", "crm", "manage", "portal", "stats", "track", "gym"]):
        return UIBlueprint(
            is_new_or_major_feature=True,
            app_type="dashboard",
            theme_palette="ocean_blue",
            recipe="dashboard_shell",
            image_category="avatars",
            components=[
                "Card", "Table", "Tabs", "Badge", "DropdownMenu", "Input",
                "NumberTicker", "Progress", "Avatar", "Button", "BorderBeam",
            ],
        )

    # Landing / Marketing page
    if any(k in text for k in ["landing", "hero", "website", "showcase", "marketing"]):
        return UIBlueprint(
            is_new_or_major_feature=True,
            app_type="landing_page",
            theme_palette="midnight_violet",
            recipe="hero_landing",
            image_category="tech_saas",
            components=[
                "Button", "Card", "Badge", "Marquee", "ShimmerButton",
                "AnimatedGradientText", "BlurFade", "NumberTicker", "BentoGrid", "DotPattern",
            ],
        )

    # Default general app — still gets kit + theme guidance so any build request
    # composes from the preinstalled components with its own visual identity.
    return UIBlueprint(
        is_new_or_major_feature=True,
        app_type="general",
        theme_palette="midnight_violet",
        image_category="tech_saas",
        components=["Card", "Button", "Badge", "Input", "Tabs", "BlurFade", "AnimatedGradientText"],
    )

