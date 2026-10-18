"""Compact component catalog + theme presets for Blockhost Studio.

Replaces the old "dump 5KB of snippet code into the model" registry. The
component implementations ship preinstalled in every workspace
(see workspace_template.py), so the catalog only needs to tell the agent
WHAT exists, WHERE to import it from, and HOW to use it — roughly 60 tokens
per component instead of 1,500+.

`lookup_design_snippet` serves this catalog; `apply_theme_preset` rewrites
the semantic token blocks in src/index.css from THEME_PRESETS.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ComponentDoc:
    name: str
    import_path: str
    summary: str
    example: str = ""

    def render(self) -> str:
        lines = [f"### {self.name}", f"```tsx", self.import_path]
        if self.example:
            lines.append(self.example)
        lines.append("```")
        lines.append(self.summary)
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# shadcn/ui primitives — preinstalled at src/components/ui/
# ---------------------------------------------------------------------------

UI_COMPONENTS: list[ComponentDoc] = [
    ComponentDoc(
        "Button", 'import { Button } from "@/components/ui/button";',
        "Variants: default | secondary | outline | ghost | destructive | link. Sizes: sm | default | lg | icon. Use for every clickable action.",
        '<Button variant="outline" size="sm" onClick={fn}><Plus className="h-4 w-4" /> Add</Button>',
    ),
    ComponentDoc(
        "Card", 'import { Card, CardHeader, CardTitle, CardDescription, CardContent, CardFooter } from "@/components/ui/card";',
        "Elevated panel with Header/Title/Description/Content/Footer slots. Replaces hand-written rounded-2xl bg-card divs.",
        '<Card><CardHeader><CardTitle>Revenue</CardTitle><CardDescription>Monthly</CardDescription></CardHeader><CardContent>...</CardContent></Card>',
    ),
    ComponentDoc(
        "Input", 'import { Input } from "@/components/ui/input";',
        "Text field with token styling. Use inside a <label> + Input pair.",
        '<Input placeholder="name@company.com" value={v} onChange={(e) => setV(e.target.value)} />',
    ),
    ComponentDoc(
        "Textarea", 'import { Textarea } from "@/components/ui/textarea";',
        "Multi-line text field, same token styling as Input.",
    ),
    ComponentDoc(
        "Label", 'import { Label } from "@/components/ui/label";',
        "Form label; pair with Input/Textarea/Switch.",
        '<Label htmlFor="email">Email</Label>',
    ),
    ComponentDoc(
        "Badge", 'import { Badge } from "@/components/ui/badge";',
        "Status chips. Variants: default | secondary | outline | success | warning | destructive.",
        '<Badge variant="success"><Check className="h-3 w-3" /> Active</Badge>',
    ),
    ComponentDoc(
        "Table", 'import { Table, TableHeader, TableBody, TableRow, TableHead, TableCell } from "@/components/ui/table";',
        "Semantic data table with sticky-ready header and hover rows. Compose rows with .map().",
        '<Table><TableHeader><TableRow><TableHead>Name</TableHead></TableRow></TableHeader><TableBody>{rows.map(r => <TableRow key={r.id}><TableCell>{r.name}</TableCell></TableRow>)}</TableBody></Table>',
    ),
    ComponentDoc(
        "Tabs", 'import { Tabs, TabsList, TabsTrigger, TabsContent } from "@/components/ui/tabs";',
        "Switch between views: value/defaultValue on <Tabs>, matching <TabsTrigger value> and <TabsContent value>.",
        '<Tabs defaultValue="overview"><TabsList><TabsTrigger value="overview">Overview</TabsTrigger></TabsList><TabsContent value="overview">...</TabsContent></Tabs>',
    ),
    ComponentDoc(
        "Dialog", 'import { Dialog, DialogTrigger, DialogContent, DialogHeader, DialogTitle, DialogDescription, DialogFooter, DialogClose } from "@/components/ui/dialog";',
        "Modal. Wrap a <DialogTrigger asChild><Button/></DialogTrigger>, content renders centered with overlay + close button.",
        '<Dialog><DialogTrigger asChild><Button>Open</Button></DialogTrigger><DialogContent><DialogHeader><DialogTitle>Title</DialogTitle></DialogHeader>...</DialogContent></Dialog>',
    ),
    ComponentDoc(
        "DropdownMenu", 'import { DropdownMenu, DropdownMenuTrigger, DropdownMenuContent, DropdownMenuItem, DropdownMenuLabel, DropdownMenuSeparator } from "@/components/ui/dropdown-menu";',
        "Context menu for row actions / user menus.",
        '<DropdownMenu><DropdownMenuTrigger asChild><Button variant="ghost" size="icon"><MoreHorizontal /></Button></DropdownMenuTrigger><DropdownMenuContent><DropdownMenuItem>Edit</DropdownMenuItem></DropdownMenuContent></DropdownMenu>',
    ),
    ComponentDoc(
        "Avatar", 'import { Avatar, AvatarImage, AvatarFallback } from "@/components/ui/avatar";',
        "User image with initials fallback.",
        '<Avatar><AvatarFallback>SK</AvatarFallback></Avatar>',
    ),
    ComponentDoc(
        "Switch", 'import { Switch } from "@/components/ui/switch";',
        "Boolean toggle (settings, filters).",
        '<Switch checked={on} onCheckedChange={setOn} />',
    ),
    ComponentDoc(
        "Tooltip", 'import { Tooltip, TooltipTrigger, TooltipContent, TooltipProvider } from "@/components/ui/tooltip";',
        "Hover hint. Wrap the app tree (or section) in <TooltipProvider> once.",
    ),
    ComponentDoc(
        "Progress", 'import { Progress } from "@/components/ui/progress";',
        "Determinate bar, value 0-100.",
        '<Progress value={72} />',
    ),
    ComponentDoc(
        "Separator", 'import { Separator } from "@/components/ui/separator";',
        "Horizontal/vertical divider tokened to border-border.",
    ),
    ComponentDoc(
        "Skeleton", 'import { Skeleton } from "@/components/ui/skeleton";',
        "Loading placeholder block.",
    ),
]

# ---------------------------------------------------------------------------
# Magic UI effects — preinstalled at src/components/magicui/
# ---------------------------------------------------------------------------

MAGICUI_COMPONENTS: list[ComponentDoc] = [
    ComponentDoc(
        "Marquee", 'import { Marquee } from "@/components/magicui/marquee";',
        "Infinite scrolling row (logos, testimonials). Props: reverse, pauseOnHover, vertical, repeat.",
        '<Marquee pauseOnHover className="[--duration:25s]">{items.map(i => <Card key={i}>...</Card>)}</Marquee>',
    ),
    ComponentDoc(
        "ShimmerButton", 'import { ShimmerButton } from "@/components/magicui/shimmer-button";',
        "Primary CTA with animated light sweep. Props: shimmerColor, shimmerDuration.",
        '<ShimmerButton onClick={fn}><Rocket className="h-4 w-4" /> Get Started</ShimmerButton>',
    ),
    ComponentDoc(
        "AnimatedGradientText", 'import { AnimatedGradientText } from "@/components/magicui/animated-gradient-text";',
        "Pill badge with looping gradient headline text. Props: gradient (tailwind from-/via-/to- classes).",
        '<AnimatedGradientText>Now in public beta</AnimatedGradientText>',
    ),
    ComponentDoc(
        "BorderBeam", 'import { BorderBeam } from "@/components/magicui/border-beam";',
        "Light beam orbiting a card border. Parent needs `relative overflow-hidden`. Props: size, duration, colorFrom, colorTo.",
        '<Card className="relative overflow-hidden"><BorderBeam duration={8} />...</Card>',
    ),
    ComponentDoc(
        "NumberTicker", 'import { NumberTicker } from "@/components/magicui/number-ticker";',
        "Counts up when scrolled into view. Props: value, prefix, suffix, delay. Use for KPIs/metrics.",
        '<NumberTicker value={48290} prefix="$" />',
    ),
    ComponentDoc(
        "BlurFade", 'import { BlurFade } from "@/components/magicui/blur-fade";',
        "Reveals content with blur+slide on scroll. Props: delay (stagger siblings by 0.05-0.15s), duration, once.",
        '<BlurFade delay={0.1}><HeroSection /></BlurFade>',
    ),
    ComponentDoc(
        "BentoGrid", 'import { BentoGrid, BentoCard } from "@/components/magicui/bento-grid";',
        "Feature bento layout. BentoCard props: name, description, ColSpan ('md:col-span-2'), RowSpan, icon, background.",
        '<BentoGrid><BentoCard name="Fast" description="..." ColSpan="md:col-span-2" icon={<Zap />}>...</BentoCard></BentoGrid>',
    ),
    ComponentDoc(
        "DotPattern", 'import { DotPattern } from "@/components/magicui/dot-pattern";',
        "Subtle dot background. Place inside `relative` hero with absolute positioning.",
    ),
    ComponentDoc(
        "GridPattern", 'import { GridPattern } from "@/components/magicui/grid-pattern";',
        "Subtle grid-line background, same usage as DotPattern.",
    ),
]

# ---------------------------------------------------------------------------
# Composition recipes — short outlines, NOT code dumps
# ---------------------------------------------------------------------------

RECIPES: dict[str, str] = {
    "hero_landing": (
        "Hero: relative <section> + DotPattern/GridPattern backdrop + BlurFade stagger "
        "(AnimatedGradientText badge -> h1 with AnimatedGradientText accent word -> muted subtitle -> "
        "ShimmerButton primary + Button variant=outline secondary -> trust badges row)."
    ),
    "stats_metrics": (
        "Metrics: grid of Cards (sm:grid-cols-2 lg:grid-cols-4); each Card: Label text top row + "
        "NumberTicker value (text-3xl font-extrabold font-mono) + Badge variant=success/warning trend."
    ),
    "data_table": (
        "Data table: Card wrapper -> header row (Input search + filter Badges/Tabs) -> Table with "
        "status column rendered as Badge variants -> row actions via DropdownMenu."
    ),
    "pricing_tiers": (
        "Pricing: 3 Cards in md:grid-cols-3; popular tier gets border-2 border-primary + Badge 'Most Popular' "
        "positioned -top-3; feature lists use Check icons; CTA = ShimmerButton on popular, Button variant=outline elsewhere."
    ),
    "auth_card": (
        "Auth: centered Card (max-w-md); brand icon tile, Title + Description, Label+Input email/password "
        "(password wrapped with show/hide ghost Button), Button submit, mode-toggle link."
    ),
    "dashboard_shell": (
        "Dashboard: flex layout, fixed/sticky aside (w-64 bg-card border-r, nav Buttons variant=ghost with "
        "active bg-primary/10 text-primary), top header with Input search, main content area max-w-7xl p-6 space-y-6."
    ),
}

CATEGORY_MAP: dict[str, list[ComponentDoc]] = {
    "ui": UI_COMPONENTS,
    "magicui": MAGICUI_COMPONENTS,
}


def get_component_doc(category: str, name: str) -> str | None:
    """Return the rendered doc for one component. category: 'ui' | 'magicui'."""
    key = name.strip().lower()
    for doc in CATEGORY_MAP.get(category.strip().lower(), []):
        if doc.name.lower() == key:
            return doc.render()
    return None


def list_components() -> dict[str, list[str]]:
    return {cat: [doc.name for doc in docs] for cat, docs in CATEGORY_MAP.items()}


def get_recipe(key: str) -> str | None:
    return RECIPES.get(key.strip().lower())


def list_recipes() -> list[str]:
    return list(RECIPES.keys())


def catalog_overview() -> str:
    """One-screen summary of everything preinstalled — injected into the system prompt."""
    ui_names = ", ".join(d.name for d in UI_COMPONENTS)
    magic_names = ", ".join(d.name for d in MAGICUI_COMPONENTS)
    recipe_names = ", ".join(RECIPES.keys())
    theme_names = ", ".join(THEME_PRESETS.keys())
    return (
        "### Preinstalled UI Kit (compose from these FIRST)\n"
        f"- shadcn/ui at `@/components/ui`: {ui_names}\n"
        f"- Magic UI at `@/components/magicui`: {magic_names}\n"
        f"- Helpers: `cn()` from `@/lib/utils`; tailwindcss-animate classes (`animate-in fade-in slide-in-from-*`); framer-motion\n"
        f"- Composition recipes (call lookup_design_snippet category='recipe'): {recipe_names}\n"
        f"- Theme presets (call apply_theme_preset): {theme_names}"
    )


# ---------------------------------------------------------------------------
# Theme presets — full semantic token sets, applied via apply_theme_preset
# ---------------------------------------------------------------------------

_THEME_VARS = (
    "background", "foreground", "card", "card-foreground", "popover", "popover-foreground",
    "primary", "primary-foreground", "secondary", "secondary-foreground", "muted",
    "muted-foreground", "accent", "accent-foreground", "destructive", "destructive-foreground",
    "border", "input", "ring",
)


def _vars(**kwargs) -> dict[str, str]:
    base = {
        "destructive": "0 84.2% 60.2%", "destructive-foreground": "0 0% 98%",
    }
    base.update({k.replace("_", "-"): v for k, v in kwargs.items()})
    missing = [v for v in _THEME_VARS if v not in base]
    if missing:
        raise ValueError(f"theme vars missing: {missing}")
    return {v: base[v] for v in _THEME_VARS}


@dataclass(frozen=True)
class ThemePreset:
    name: str
    vibe: str
    light: dict[str, str]
    dark: dict[str, str]


THEME_PRESETS: dict[str, ThemePreset] = {
    "zinc_emerald": ThemePreset(
        "zinc_emerald",
        "Neutral zinc with emerald brand accent. Clean SaaS default; works light or dark.",
        _vars(background="0 0% 100%", foreground="240 10% 3.9%", card="0 0% 100%", card_foreground="240 10% 3.9%",
              popover="0 0% 100%", popover_foreground="240 10% 3.9%", primary="158 64% 42%", primary_foreground="0 0% 100%",
              secondary="240 4.8% 95.9%", secondary_foreground="240 5.9% 10%", muted="240 4.8% 95.9%",
              muted_foreground="240 3.8% 46.1%", accent="240 4.8% 95.9%", accent_foreground="240 5.9% 10%",
              border="240 5.9% 90%", input="240 5.9% 90%", ring="158 64% 42%"),
        _vars(background="240 10% 3.9%", foreground="0 0% 98%", card="240 10% 5.9%", card_foreground="0 0% 98%",
              popover="240 10% 5.9%", popover_foreground="0 0% 98%", primary="158 64% 42%", primary_foreground="0 0% 100%",
              secondary="240 3.7% 15.9%", secondary_foreground="0 0% 98%", muted="240 3.7% 15.9%",
              muted_foreground="240 5% 64.9%", accent="240 3.7% 15.9%", accent_foreground="0 0% 98%",
              border="240 3.7% 15.9%", input="240 3.7% 15.9%", ring="158 64% 42%"),
    ),
    "midnight_violet": ThemePreset(
        "midnight_violet",
        "Deep midnight surfaces with violet brand glow. Premium AI/tech products.",
        _vars(background="0 0% 100%", foreground="240 10% 3.9%", card="0 0% 100%", card_foreground="240 10% 3.9%",
              popover="0 0% 100%", popover_foreground="240 10% 3.9%", primary="262 83% 58%", primary_foreground="0 0% 100%",
              secondary="240 4.8% 95.9%", secondary_foreground="240 5.9% 10%", muted="240 4.8% 95.9%",
              muted_foreground="240 3.8% 46.1%", accent="252 95% 96%", accent_foreground="262 83% 40%",
              border="240 5.9% 90%", input="240 5.9% 90%", ring="262 83% 58%"),
        _vars(background="240 13% 4.5%", foreground="0 0% 98%", card="240 11% 6.5%", card_foreground="0 0% 98%",
              popover="240 11% 6.5%", popover_foreground="0 0% 98%", primary="263 84% 66%", primary_foreground="0 0% 100%",
              secondary="240 6% 12%", secondary_foreground="0 0% 98%", muted="240 6% 12%",
              muted_foreground="240 5% 64.9%", accent="258 30% 16%", accent_foreground="260 60% 85%",
              border="240 6% 14%", input="240 6% 14%", ring="263 84% 66%"),
    ),
    "ocean_blue": ThemePreset(
        "ocean_blue",
        "Blue primary on cool neutrals. Fintech, analytics, enterprise dashboards.",
        _vars(background="210 40% 98%", foreground="222 47% 11%", card="0 0% 100%", card_foreground="222 47% 11%",
              popover="0 0% 100%", popover_foreground="222 47% 11%", primary="217 91% 55%", primary_foreground="210 40% 98%",
              secondary="210 40% 94%", secondary_foreground="222 47% 11%", muted="210 40% 94%",
              muted_foreground="215 16% 45%", accent="214 60% 94%", accent_foreground="217 91% 40%",
              border="214 30% 88%", input="214 30% 88%", ring="217 91% 55%"),
        _vars(background="222 47% 6%", foreground="210 40% 98%", card="222 42% 9%", card_foreground="210 40% 98%",
              popover="222 42% 9%", popover_foreground="210 40% 98%", primary="217 91% 62%", primary_foreground="222 47% 6%",
              secondary="222 30% 14%", secondary_foreground="210 40% 98%", muted="222 30% 14%",
              muted_foreground="215 20% 65%", accent="222 30% 18%", accent_foreground="213 60% 85%",
              border="222 25% 16%", input="222 25% 16%", ring="217 91% 62%"),
    ),
    "ember_sunset": ThemePreset(
        "ember_sunset",
        "Warm orange brand on charcoal. Food, delivery, lifestyle, commerce.",
        _vars(background="20 33% 98%", foreground="24 10% 10%", card="0 0% 100%", card_foreground="24 10% 10%",
              popover="0 0% 100%", popover_foreground="24 10% 10%", primary="24 95% 50%", primary_foreground="0 0% 100%",
              secondary="30 30% 94%", secondary_foreground="24 10% 10%", muted="30 30% 94%",
              muted_foreground="25 8% 45%", accent="30 60% 94%", accent_foreground="24 95% 40%",
              border="28 20% 88%", input="28 20% 88%", ring="24 95% 50%"),
        _vars(background="20 14% 5.5%", foreground="30 25% 96%", card="20 12% 8%", card_foreground="30 25% 96%",
              popover="20 12% 8%", popover_foreground="30 25% 96%", primary="24 95% 55%", primary_foreground="20 14% 5.5%",
              secondary="20 8% 13%", secondary_foreground="30 25% 96%", muted="20 8% 13%",
              muted_foreground="25 10% 62%", accent="20 10% 16%", accent_foreground="30 50% 82%",
              border="20 8% 15%", input="20 8% 15%", ring="24 95% 55%"),
    ),
    "rose_dawn": ThemePreset(
        "rose_dawn",
        "Pink/rose brand with soft neutrals. Fashion, beauty, media, social.",
        _vars(background="0 0% 100%", foreground="240 10% 3.9%", card="0 0% 100%", card_foreground="240 10% 3.9%",
              popover="0 0% 100%", popover_foreground="240 10% 3.9%", primary="330 81% 55%", primary_foreground="0 0% 100%",
              secondary="240 4.8% 95.9%", secondary_foreground="240 5.9% 10%", muted="240 4.8% 95.9%",
              muted_foreground="240 3.8% 46.1%", accent="340 70% 96%", accent_foreground="330 81% 40%",
              border="240 5.9% 90%", input="240 5.9% 90%", ring="330 81% 55%"),
        _vars(background="340 15% 5%", foreground="0 0% 98%", card="340 12% 7.5%", card_foreground="0 0% 98%",
              popover="340 12% 7.5%", popover_foreground="0 0% 98%", primary="330 81% 62%", primary_foreground="340 15% 5%",
              secondary="340 8% 13%", secondary_foreground="0 0% 98%", muted="340 8% 13%",
              muted_foreground="340 6% 66%", accent="340 10% 16%", accent_foreground="340 40% 85%",
              border="340 8% 15%", input="340 8% 15%", ring="330 81% 62%"),
    ),
    "forest_green": ThemePreset(
        "forest_green",
        "Emerald/green brand on deep slate. Finance, sustainability, health, productivity.",
        _vars(background="160 20% 98%", foreground="170 30% 10%", card="0 0% 100%", card_foreground="170 30% 10%",
              popover="0 0% 100%", popover_foreground="170 30% 10%", primary="158 64% 40%", primary_foreground="0 0% 100%",
              secondary="160 20% 93%", secondary_foreground="170 30% 10%", muted="160 20% 93%",
              muted_foreground="170 10% 42%", accent="155 40% 92%", accent_foreground="158 64% 30%",
              border="160 15% 88%", input="160 15% 88%", ring="158 64% 40%"),
        _vars(background="180 15% 4.5%", foreground="160 20% 97%", card="180 12% 6.5%", card_foreground="160 20% 97%",
              popover="180 12% 6.5%", popover_foreground="160 20% 97%", primary="158 64% 46%", primary_foreground="180 15% 4.5%",
              secondary="180 10% 12%", secondary_foreground="160 20% 97%", muted="180 10% 12%",
              muted_foreground="165 8% 62%", accent="170 12% 15%", accent_foreground="155 40% 82%",
              border="180 8% 14%", input="180 8% 14%", ring="158 64% 46%"),
    ),
}


def apply_theme_to_css(css: str, preset_name: str, dark_mode: bool = True) -> str:
    """Rewrite the sentinel-marked theme blocks inside src/index.css content.

    Returns the new CSS string. Raises KeyError for unknown presets.
    """
    preset = THEME_PRESETS[preset_name]

    def render_block(selector: str, vars_map: dict[str, str]) -> str:
        lines = [f"  {selector} {{"] + [f"    --{k}: {v};" for k, v in vars_map.items()] + ["  }"]
        return "\n".join(lines)

    import re

    def replace_marked(css: str, marker: str, block: str) -> str:
        pattern = re.compile(
            rf"(?P<open>/\* blockhost:theme-{marker}:start \*/\n)(?P<body>.*?)(?P<close>\s*/\* blockhost:theme-{marker}:end \*/)",
            re.DOTALL,
        )
        if not pattern.search(css):
            raise ValueError(
                f"src/index.css is missing the blockhost:theme-{marker} sentinel markers; "
                "restore them or regenerate the file from the workspace template."
            )
        return pattern.sub(lambda m: m.group("open") + block + "\n  " + m.group("close"), css)

    css = replace_marked(css, "light", render_block(":root", preset.light))
    css = replace_marked(css, "dark", render_block(".dark", preset.dark))
    return css


def theme_preset_list() -> str:
    return ", ".join(f"{p.name} ({p.vibe})" for p in THEME_PRESETS.values())


# ---------------------------------------------------------------------------
# Verified Unsplash CDN Image Placeholders
# ---------------------------------------------------------------------------

UNSPLASH_COLLECTIONS: dict[str, list[dict[str, str]]] = {
    "ecommerce": [
        {"name": "Sneakers", "url": "https://images.unsplash.com/photo-1542291026-7eec264c27ff?auto=format&fit=crop&w=600&q=80"},
        {"name": "Wireless Headphones", "url": "https://images.unsplash.com/photo-1505740420928-5e560c06d30e?auto=format&fit=crop&w=600&q=80"},
        {"name": "Minimalist Watch", "url": "https://images.unsplash.com/photo-1523275335684-37898b6baf30?auto=format&fit=crop&w=600&q=80"},
        {"name": "Travel Backpack", "url": "https://images.unsplash.com/photo-1553062407-98eeb64c6a62?auto=format&fit=crop&w=600&q=80"},
        {"name": "Smart Watch", "url": "https://images.unsplash.com/photo-1522335789203-aabd1fc54bc9?auto=format&fit=crop&w=600&q=80"},
        {"name": "Sunglasses", "url": "https://images.unsplash.com/photo-1572635196237-14b3f281503f?auto=format&fit=crop&w=600&q=80"},
    ],
    "food_grocery": [
        {"name": "Fresh Organic Veggies", "url": "https://images.unsplash.com/photo-1540420773420-3366772f4999?auto=format&fit=crop&w=600&q=80"},
        {"name": "Artisan Bakery Bread", "url": "https://images.unsplash.com/photo-1509440159596-0249088772ff?auto=format&fit=crop&w=600&q=80"},
        {"name": "Fresh Citrus & Berries", "url": "https://images.unsplash.com/photo-1619566636858-adf3ef46400b?auto=format&fit=crop&w=600&q=80"},
        {"name": "Gourmet Pasta & Olive Oil", "url": "https://images.unsplash.com/photo-1551183053-bf91a1d81141?auto=format&fit=crop&w=600&q=80"},
        {"name": "Farm Fresh Dairy & Milk", "url": "https://images.unsplash.com/photo-1550583724-b2692b85b150?auto=format&fit=crop&w=600&q=80"},
        {"name": "Supermarket Aisles", "url": "https://images.unsplash.com/photo-1578916171728-46686eac8d58?auto=format&fit=crop&w=600&q=80"},
    ],
    "avatars": [
        {"name": "Sarah Chen", "url": "https://images.unsplash.com/photo-1494790108377-be9c29b29330?auto=format&fit=crop&w=200&q=80"},
        {"name": "Alex Rivera", "url": "https://images.unsplash.com/photo-1507003211169-0a1dd7228f2d?auto=format&fit=crop&w=200&q=80"},
        {"name": "Priya Sharma", "url": "https://images.unsplash.com/photo-1573496359142-b8d87734a5a2?auto=format&fit=crop&w=200&q=80"},
        {"name": "David Kim", "url": "https://images.unsplash.com/photo-1500648767791-00dcc994a43e?auto=format&fit=crop&w=200&q=80"},
    ],
    "tech_saas": [
        {"name": "Analytics Dashboard Mock", "url": "https://images.unsplash.com/photo-1551288049-bebda4e38f71?auto=format&fit=crop&w=800&q=80"},
        {"name": "Modern Workspace Laptop", "url": "https://images.unsplash.com/photo-1498050108023-c5249f4df085?auto=format&fit=crop&w=800&q=80"},
        {"name": "Cloud Data Server", "url": "https://images.unsplash.com/photo-1558494949-ef010cbdcc31?auto=format&fit=crop&w=800&q=80"},
    ],
    "restaurant_cafe": [
        {"name": "Artisan Coffee Latte", "url": "https://images.unsplash.com/photo-1501339847302-ac426a4a7cbb?auto=format&fit=crop&w=600&q=80"},
        {"name": "Wood-fired Pizza", "url": "https://images.unsplash.com/photo-1513104890138-7c749659a591?auto=format&fit=crop&w=600&q=80"},
        {"name": "Gourmet Burger & Fries", "url": "https://images.unsplash.com/photo-1568901346375-23c9450c58cd?auto=format&fit=crop&w=600&q=80"},
    ],
}


def get_image_collection(category: str) -> str:
    """Return formatted markdown with verified Unsplash CDN URLs for a category."""
    cat = category.strip().lower()
    if cat == "all":
        return "\n\n".join(
            f"### Category: {k}\n" + "\n".join(f"- **{img['name']}**: `{img['url']}`" for img in imgs)
            for k, imgs in UNSPLASH_COLLECTIONS.items()
        )
    imgs = UNSPLASH_COLLECTIONS.get(cat)
    if not imgs:
        return f"Unknown image category '{category}'. Available: {list_image_categories()}"
    lines = [f"### Verified Unsplash Placeholders: {cat}", "Always use valid image tags with object-cover and rounded corners:"]
    for img in imgs:
        lines.append(f'- **{img["name"]}**: `{img["url"]}`')
    return "\n".join(lines)


def list_image_categories() -> str:
    return ", ".join(UNSPLASH_COLLECTIONS.keys())

