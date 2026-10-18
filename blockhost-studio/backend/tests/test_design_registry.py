"""Tests for the Studio UI kit: workspace template, component catalog, theme
presets, and the UI Blueprint planner."""

import json
import re

import pytest

from backend.trivia.agent.component_catalog import (
    MAGICUI_COMPONENTS,
    RECIPES,
    THEME_PRESETS,
    UI_COMPONENTS,
    apply_theme_to_css,
    catalog_overview,
    get_component_doc,
    get_recipe,
)
from backend.trivia.agent.blueprint import formulate_blueprint
from backend.trivia.agent import workspace_template as wt


# ---------------------------------------------------------------------------
# Component catalog
# ---------------------------------------------------------------------------

def test_catalog_lists_core_shadcn_components():
    names = [c.name for c in UI_COMPONENTS]
    for expected in ("Button", "Card", "Input", "Badge", "Table", "Tabs", "Dialog", "DropdownMenu"):
        assert expected in names


def test_catalog_lists_core_magicui_components():
    names = [c.name for c in MAGICUI_COMPONENTS]
    for expected in ("Marquee", "ShimmerButton", "BorderBeam", "NumberTicker", "BlurFade", "BentoGrid"):
        assert expected in names


def test_get_component_doc_resolves_import_paths():
    doc = get_component_doc("ui", "button")
    assert doc is not None
    assert '@/components/ui/button"' in doc
    assert get_component_doc("magicui", "marquee") is not None
    assert get_component_doc("ui", "does_not_exist") is None


def test_get_recipe_and_overview():
    assert "ShimmerButton" in get_recipe("hero_landing")
    assert get_recipe("nope") is None
    overview = catalog_overview()
    assert "@/components/ui" in overview
    assert "apply_theme_preset" in overview


# ---------------------------------------------------------------------------
# Workspace template <-> catalog consistency
# ---------------------------------------------------------------------------

def test_every_catalog_component_has_a_template_file():
    def norm(name: str) -> str:
        return name.lower().replace(" ", "").replace("-", "").replace("_", "")

    ui_files = {norm(path.split("/")[-1].replace(".tsx", "")) for path in wt.UI_COMPONENTS}
    for doc in UI_COMPONENTS:
        assert norm(doc.name) in ui_files, f"missing template for {doc.name}"
    magic_files = {norm(path.split("/")[-1].replace(".tsx", "")) for path in wt.MAGICUI_COMPONENTS}
    for doc in MAGICUI_COMPONENTS:
        assert norm(doc.name) in magic_files, f"missing template for {doc.name}"


def test_template_deps_cover_all_component_imports():
    package = json.loads(wt.PACKAGE_JSON)
    deps = {**package["dependencies"], **package["devDependencies"]}
    blob = "\n".join(wt.UI_COMPONENTS.values()) + "\n".join(wt.MAGICUI_COMPONENTS.values())
    for pkg in re.findall(r'from ["\']([^"\']+)["\']', blob):
        if pkg.startswith(".") or pkg.startswith("@/"):
            continue  # workspace alias / relative imports
        if pkg.startswith("@"):
            scoped = pkg.rsplit("@", 1)[0] if pkg.count("@") > 1 else pkg
            assert scoped in deps, f"scoped package {scoped} missing from package.json"
        else:
            base = pkg.split("/")[0]
            assert base in deps, f"package {pkg} (base {base}) missing from package.json"
    assert "tailwindcss-animate" in deps
    assert "framer-motion" in deps


def test_template_exports_cn_helper():
    assert "export function cn" in wt.LIB_UTILS
    assert "import App" in wt.MAIN_TSX


# ---------------------------------------------------------------------------
# Theme presets
# ---------------------------------------------------------------------------

def test_apply_theme_to_css_rewrites_both_variants():
    css = apply_theme_to_css(wt.INDEX_CSS, "midnight_violet")
    assert "--primary: 263 84% 66%;" in css  # midnight dark primary
    assert "262 83% 58%" in css  # midnight light primary
    # sentinel markers preserved for future re-application
    assert css.count("blockhost:theme-light:start") == 1
    assert css.count("blockhost:theme-dark:start") == 1


def test_apply_theme_to_css_unknown_preset_raises():
    with pytest.raises(KeyError):
        apply_theme_to_css(wt.INDEX_CSS, "does_not_exist")


def test_theme_presets_have_full_var_sets():
    from backend.trivia.agent.component_catalog import _THEME_VARS
    for preset in THEME_PRESETS.values():
        for variant in (preset.light, preset.dark):
            assert set(variant.keys()) == set(_THEME_VARS)


# ---------------------------------------------------------------------------
# Blueprint planner
# ---------------------------------------------------------------------------

def test_formulate_blueprint_identifies_dashboard():
    bp = formulate_blueprint("Build a gym management dashboard with real-time stats and customer list")
    assert bp.is_new_or_major_feature is True
    assert bp.app_type == "dashboard"
    assert bp.theme_palette in THEME_PRESETS
    assert "Table" in bp.components
    assert "NumberTicker" in bp.components
    summary = bp.get_context_summary()
    assert "Architectural UI Blueprint" in summary
    assert "apply_theme_preset" in summary


def test_formulate_blueprint_identifies_pricing():
    bp = formulate_blueprint("Create a pricing tiers page for our SaaS app")
    assert bp.app_type == "pricing_page"
    assert "ShimmerButton" in bp.components
    assert bp.recipe == "pricing_tiers"


def test_formulate_blueprint_identifies_auth():
    bp = formulate_blueprint("I need a login and sign-up page for users")
    assert bp.app_type == "auth_page"
    assert "Input" in bp.components
    assert bp.recipe == "auth_card"


def test_formulate_blueprint_general_builds_still_get_kit():
    bp = formulate_blueprint("Build an e-commerce storefront with festive deals")
    assert bp.is_new_or_major_feature is True
    assert bp.theme_palette in THEME_PRESETS
    assert len(bp.components) > 0


def test_formulate_blueprint_detects_minor_edit():
    bp = formulate_blueprint("change the button color to red")
    assert bp.is_new_or_major_feature is False
    assert bp.app_type == "minor_edit"
    assert bp.get_context_summary() == ""


# ---------------------------------------------------------------------------
# Legacy registry (still used by the no-API-key fallback model)
# ---------------------------------------------------------------------------

def test_legacy_registry_still_available_for_fallback_model():
    from backend.trivia.agent.design_registry import get_design_snippet, list_available_snippets
    catalog = list_available_snippets()
    assert "layout" in catalog and "metrics" in catalog
    code = get_design_snippet("metrics", "stats_4_card_trend")
    assert code and "bg-card" in code


# ---------------------------------------------------------------------------
# Agent tools wiring
# ---------------------------------------------------------------------------

def test_workspace_tools_include_kit_tools(tmp_path):
    from backend.trivia.agent.tools import create_workspace_tools

    tools = create_workspace_tools(str(tmp_path))
    names = {t.name for t in tools}
    assert {"install_npm_package", "apply_theme_preset", "lookup_design_snippet"} <= names


def test_apply_theme_preset_tool_rewrites_css(tmp_path):
    from backend.trivia.agent.tools import create_workspace_tools

    src = tmp_path / "src"
    src.mkdir()
    (src / "index.css").write_text(wt.INDEX_CSS, encoding="utf-8")

    tools = {t.name: t for t in create_workspace_tools(str(tmp_path))}
    result = tools["apply_theme_preset"].invoke({"palette": "rose_dawn"})
    assert "applied" in result.lower()
    css = (src / "index.css").read_text(encoding="utf-8")
    assert "330 81% 62%" in css  # rose_dawn dark primary


def test_apply_theme_preset_tool_rejects_unknown(tmp_path):
    from backend.trivia.agent.tools import create_workspace_tools

    tools = {t.name: t for t in create_workspace_tools(str(tmp_path))}
    result = tools["apply_theme_preset"].invoke({"palette": "nope"})
    assert "unknown palette" in result.lower()


def test_install_npm_package_validates_names(tmp_path):
    from backend.trivia.agent.tools import create_workspace_tools

    tools = {t.name: t for t in create_workspace_tools(str(tmp_path))}
    bad = tools["install_npm_package"].invoke({"package_name": "evil; rm -rf /"})
    assert "invalid" in bad.lower()


def test_unsplash_image_collections_available():
    from backend.trivia.agent.component_catalog import get_image_collection, list_image_categories

    categories = list_image_categories()
    assert "ecommerce" in categories
    assert "food_grocery" in categories
    assert "avatars" in categories

    ecom = get_image_collection("ecommerce")
    assert "images.unsplash.com" in ecom
    assert "Sneakers" in ecom


def test_lookup_design_snippet_returns_unsplash_images(tmp_path):
    from backend.trivia.agent.tools import create_workspace_tools

    tools = {t.name: t for t in create_workspace_tools(str(tmp_path))}
    res = tools["lookup_design_snippet"].invoke({"category": "image", "snippet_key": "food_grocery"})
    assert "images.unsplash.com" in res
    assert "Veggies" in res


def test_blueprint_recommends_domain_images():
    bp_mall = formulate_blueprint("build an organic grocery mart landing page")
    assert bp_mall.image_category == "food_grocery"
    assert "Visual Assets" in bp_mall.get_context_summary()

