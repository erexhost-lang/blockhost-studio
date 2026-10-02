# Xania Framework: Agent Prompt & Guidelines

This document provides comprehensive instructions and context for any AI agent tasked with building, debugging, or modifying applications using the **Xania** framework.

## 1. What is Xania?
Xania is a pure Python full-stack web framework that uses a declarative, component-based programming model (similar to React or Vue) but written **100% in Python**. 
- It has **no templating engine** (no Jinja, no Mustache syntax). You build UI using Python objects.
- It uses **WebSockets** and a sophisticated Virtual DOM (VDOM) engine to push surgical DOM patches to the browser instantly.
- It provides built-in integration with **Alpine.js** for client-side micro-interactions.

## 2. Core Concepts & Syntax

### No Templates! Pure Python Elements
Instead of writing HTML tags, you import and instantiate Python classes representing HTML elements from `xania.renderer.elements`.

```python
from xania.renderer.elements import Div, P, Button, Span

# Attributes are passed as kwargs (class -> class_name)
Div(
    H1("Hello World", class_name="text-2xl font-bold"),
    P(f"Dynamic Python text: {my_var}")
)
```

### Components and State (Reactivity)
Xania manages reactivity through the `Component` class and a `State` proxy.
1. Define state by returning a dictionary from `initial_state(self)`.
2. Define event handlers by creating methods prefixed with `on_`. Xania automatically passes the `state` and `payload`.
3. Mutate `state` directly in the handler using standard Python assignment (`state.count += 1`). No `.value` or `setState()` needed!

```python
from xania.renderer.component import Component
from xania.renderer.state import State
from xania.renderer.elements import Div, Button

class Counter(Component):
    def initial_state(self):
        return {"count": 0}

    def on_increment(self, state: State, payload):
        state.count += 1

    def render(self, state: State):
        return Div(
            Button("Increment", onclick=self.action("increment")),
            Div(f"Count: {state.count}")
        )
```

## 3. File-Based Routing
Xania uses a Next.js style file-based router within the `app/` directory.

- **Basic Routes**: Creating `app/dashboard/page.py` automatically maps to the `/dashboard` URL.
- **Root Component**: Inside `page.py`, the component class MUST be named `Page` (i.e. `class Page(Component):`).
- **Dynamic Routes**: Wrap a folder name in brackets (e.g. `app/users/[user_id]/page.py`). Coerce the URL parameter in the `__init__` method:
  ```python
  class Page(Component):
      def __init__(self, user_id: int): # Automatically coerces string to int
          super().__init__()
          self.user_id = user_id
  ```

### Layouts & SPA Navigation
- The `app/layout.py` file wraps pages. Use the `Slot(children)` element to designate where the `page.py` content renders.
- For links, simply use `A("Link", href="/route")`. Xania's client runtime intercepts anchor tags automatically for blazing fast SPA transitions.

## 4. Forms and Input Binding
Xania does not use `v-model`. It automatically extracts and serializes values.

**Individual Inputs:**
```python
# Event payload automatically contains the input's 'value'
Input(type="text", oninput=self.action("update_text")) 
```

**Full Forms:**
Wrap inputs in a `Form` and use `data_action`. Xania will intercept the submission, serialize all inputs (by `name`), and send a JSON dictionary payload to the backend.
```python
Form(
    Input(type="text", name="username"),
    Input(type="password", name="pwd"),
    Button("Login", type="submit"),
    data_action="login" # Triggers def on_login(self, state, payload):
)
```

## 5. Alpine.js Integration (CRITICAL)
Xania delegates visual state (dropdowns, modals, transitions) to Alpine.js. 

**Attribute Translation Rules:**
Xania translates Python keyword arguments into HTML attributes:
- `x_show` -> `x-show`
- `_at_click` -> `@click`
- `x_data` -> `x-data`

**THE DICTIONARY UNPACKING FIX (IMPORTANT):**
Because Python variables cannot contain colons (`:`) or dots (`.`), and Xania only converts `_` to `-`, you **CANNOT** use kwargs for complex Alpine directives like `@click.outside` or `x-transition:enter`. You **MUST** use Python dictionary unpacking `**{}` to inject them safely:

```python
# WRONG (Produces broken `x-transition--enter` or `@click-outside`):
Div(x_transition__enter="...", _at_click_outside="open = false")

# CORRECT:
Div(
    **{
        "x-transition:enter": "transition ease-out duration-300",
        "@click.outside": "open = false"
    }
)
```

## 6. Common Pitfalls & Agent Gotchas
1. **Raw HTML / SVGs:** Xania escapes strings to prevent XSS. **Do not** pass raw `<svg>` HTML strings as text into components (e.g., `Button("<svg>...</svg>")`). It will render the literal HTML text on screen and break the layout. Use Unicode characters (`☰`), or construct the SVG properly using elements if available.
2. **List Rendering:** Do not look for template loops. Use Python list comprehensions and the unpacking operator `*`: `Ul(*[Li(item) for item in items])`.
3. **No Page Reloads:** Since mutations are sent via WebSockets, never write manual `window.location.reload()` logic for standard state updates.
