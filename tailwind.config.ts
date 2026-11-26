// Task S1-HM-04 · Design tokens and safety colour test · generated from Figma (Zaad_Design_File) — do not edit by hand
// Usage: import './tokens.css' once in main.tsx. Toggle dark mode with <html data-theme="dark">.
import type { Config } from 'tailwindcss'

const config: Config = {
  "darkMode": [
    "selector",
    "[data-theme=\"dark\"]"
  ],
  "content": [
    "./index.html",
    "./src/**/*.{ts,tsx}"
  ],
  "theme": {
    "screens": {
      "tablet": "768px",
      "desktop": "1280px"
    },
    "extend": {
      "colors": {
        "brand": {
          "primary": "var(--zd-brand-primary)",
          "primary-pressed": "var(--zd-brand-primary-pressed)",
          "primary-subtle": "var(--zd-brand-primary-subtle)",
          "accent": "var(--zd-brand-accent)",
          "accent-subtle": "var(--zd-brand-accent-subtle)",
          "primary-hover": "var(--zd-brand-primary-hover)",
          "accent-hover": "var(--zd-brand-accent-hover)"
        },
        "text": {
          "primary": "var(--zd-text-primary)",
          "secondary": "var(--zd-text-secondary)",
          "tertiary": "var(--zd-text-tertiary)",
          "inverse": "var(--zd-text-inverse)",
          "disabled": "var(--zd-text-disabled)",
          "on-primary": "var(--zd-text-on-primary)",
          "on-accent": "var(--zd-text-on-accent)",
          "link": "var(--zd-text-link)",
          "heading-accent": "var(--zd-text-heading-accent)"
        },
        "surface": {
          "base": "var(--zd-surface-base)",
          "muted": "var(--zd-surface-muted)",
          "disabled": "var(--zd-surface-disabled)",
          "raised": "var(--zd-surface-raised)",
          "sunken": "var(--zd-surface-sunken)",
          "inverse": "var(--zd-surface-inverse)",
          "hover": "var(--zd-surface-hover)",
          "pressed": "var(--zd-surface-pressed)",
          "selected": "var(--zd-surface-selected)"
        },
        "border": {
          "default": "var(--zd-border-default)",
          "strong": "var(--zd-border-strong)",
          "focus": "var(--zd-border-focus)",
          "subtle": "var(--zd-border-subtle)",
          "selected": "var(--zd-border-selected)",
          "error": "var(--zd-border-error)"
        },
        "overlay": {
          "image": "var(--zd-overlay-image)",
          "scrim": "var(--zd-overlay-scrim)",
          "hover": "var(--zd-overlay-hover)"
        },
        "icon": {
          "default": "var(--zd-icon-default)",
          "muted": "var(--zd-icon-muted)",
          "active": "var(--zd-icon-active)",
          "disabled": "var(--zd-icon-disabled)",
          "inverse": "var(--zd-icon-inverse)"
        },
        "focus": {
          "ring": "var(--zd-focus-ring)"
        },
        "control": {
          "checked": "var(--zd-control-checked)",
          "checked-fg": "var(--zd-control-checked-fg)",
          "unchecked-border": "var(--zd-control-unchecked-border)",
          "track-off": "var(--zd-control-track-off)",
          "track-on": "var(--zd-control-track-on)",
          "thumb": "var(--zd-control-thumb)"
        },
        "status": {
          "success": {
            "solid": "var(--zd-status-success-solid)",
            "text": "var(--zd-status-success-text)",
            "bg": "var(--zd-status-success-bg)",
            "border": "var(--zd-status-success-border)",
            "icon": "var(--zd-status-success-icon)"
          },
          "warning": {
            "solid": "var(--zd-status-warning-solid)",
            "text": "var(--zd-status-warning-text)",
            "bg": "var(--zd-status-warning-bg)",
            "border": "var(--zd-status-warning-border)",
            "icon": "var(--zd-status-warning-icon)"
          },
          "error": {
            "solid": "var(--zd-status-error-solid)",
            "text": "var(--zd-status-error-text)",
            "bg": "var(--zd-status-error-bg)",
            "border": "var(--zd-status-error-border)",
            "icon": "var(--zd-status-error-icon)"
          },
          "info": {
            "solid": "var(--zd-status-info-solid)",
            "text": "var(--zd-status-info-text)",
            "bg": "var(--zd-status-info-bg)",
            "border": "var(--zd-status-info-border)",
            "icon": "var(--zd-status-info-icon)"
          },
          "neutral": {
            "solid": "var(--zd-status-neutral-solid)",
            "text": "var(--zd-status-neutral-text)",
            "bg": "var(--zd-status-neutral-bg)",
            "border": "var(--zd-status-neutral-border)",
            "icon": "var(--zd-status-neutral-icon)"
          }
        },
        "primitive": {
          "yellow": {
            "500": "var(--zd-yellow-500)",
            "600": "var(--zd-yellow-600)",
            "50": "var(--zd-yellow-50)",
            "100": "var(--zd-yellow-100)",
            "200": "var(--zd-yellow-200)",
            "300": "var(--zd-yellow-300)",
            "400": "var(--zd-yellow-400)",
            "700": "var(--zd-yellow-700)",
            "800": "var(--zd-yellow-800)",
            "900": "var(--zd-yellow-900)"
          },
          "red": {
            "500": "var(--zd-red-500)",
            "50": "var(--zd-red-50)",
            "100": "var(--zd-red-100)",
            "200": "var(--zd-red-200)",
            "300": "var(--zd-red-300)",
            "400": "var(--zd-red-400)",
            "600": "var(--zd-red-600)",
            "700": "var(--zd-red-700)",
            "800": "var(--zd-red-800)",
            "900": "var(--zd-red-900)"
          },
          "neutral": {
            "900": "var(--zd-neutral-900)",
            "700": "var(--zd-neutral-700)",
            "500": "var(--zd-neutral-500)",
            "400": "var(--zd-neutral-400)",
            "300": "var(--zd-neutral-300)",
            "200": "var(--zd-neutral-200)",
            "100": "var(--zd-neutral-100)",
            "0": "var(--zd-neutral-0)",
            "50": "var(--zd-neutral-50)",
            "150": "var(--zd-neutral-150)",
            "600": "var(--zd-neutral-600)",
            "800": "var(--zd-neutral-800)",
            "950": "var(--zd-neutral-950)"
          },
          "green": {
            "600": "var(--zd-green-600)",
            "50": "var(--zd-green-50)",
            "100": "var(--zd-green-100)",
            "300": "var(--zd-green-300)",
            "500": "var(--zd-green-500)",
            "700": "var(--zd-green-700)"
          },
          "amber": {
            "700": "var(--zd-amber-700)",
            "50": "var(--zd-amber-50)",
            "100": "var(--zd-amber-100)",
            "300": "var(--zd-amber-300)",
            "500": "var(--zd-amber-500)",
            "600": "var(--zd-amber-600)",
            "800": "var(--zd-amber-800)"
          },
          "crimson": {
            "700": "var(--zd-crimson-700)",
            "50": "var(--zd-crimson-50)",
            "100": "var(--zd-crimson-100)",
            "300": "var(--zd-crimson-300)",
            "500": "var(--zd-crimson-500)",
            "600": "var(--zd-crimson-600)",
            "800": "var(--zd-crimson-800)"
          },
          "blue": {
            "600": "var(--zd-blue-600)",
            "50": "var(--zd-blue-50)",
            "100": "var(--zd-blue-100)",
            "300": "var(--zd-blue-300)",
            "500": "var(--zd-blue-500)",
            "700": "var(--zd-blue-700)"
          },
          "alpha": {
            "black-40": "var(--zd-alpha-black-40)",
            "black-50": "var(--zd-alpha-black-50)",
            "black-08": "var(--zd-alpha-black-08)",
            "white-12": "var(--zd-alpha-white-12)",
            "yellow-32": "var(--zd-alpha-yellow-32)"
          }
        }
      },
      "spacing": {
        "1": "var(--zd-space-1)",
        "2": "var(--zd-space-2)",
        "3": "var(--zd-space-3)",
        "4": "var(--zd-space-4)",
        "5": "var(--zd-space-5)",
        "6": "var(--zd-space-6)",
        "8": "var(--zd-space-8)",
        "10": "var(--zd-space-10)",
        "12": "var(--zd-space-12)",
        "0": "var(--zd-space-0)",
        "0.5": "var(--zd-space-0-5)",
        "1.5": "var(--zd-space-1-5)",
        "16": "var(--zd-space-16)",
        "20": "var(--zd-space-20)",
        "24": "var(--zd-space-24)"
      },
      "borderRadius": {
        "sm": "var(--zd-radius-sm)",
        "md": "var(--zd-radius-md)",
        "lg": "var(--zd-radius-lg)",
        "full": "var(--zd-radius-full)",
        "none": "var(--zd-radius-none)",
        "xs": "var(--zd-radius-xs)",
        "xl": "var(--zd-radius-xl)",
        "DEFAULT": "var(--zd-radius-sm)"
      },
      "fontSize": {
        "display": [
          "var(--zd-display-size)",
          {
            "lineHeight": "var(--zd-display-line-height)",
            "fontWeight": "700"
          }
        ],
        "h1": [
          "var(--zd-h1-size)",
          {
            "lineHeight": "var(--zd-h1-line-height)",
            "fontWeight": "700"
          }
        ],
        "h2": [
          "var(--zd-h2-size)",
          {
            "lineHeight": "var(--zd-h2-line-height)",
            "fontWeight": "700"
          }
        ],
        "h3": [
          "var(--zd-h3-size)",
          {
            "lineHeight": "var(--zd-h3-line-height)",
            "fontWeight": "700"
          }
        ],
        "body-lg": [
          "var(--zd-body-lg-size)",
          {
            "lineHeight": "var(--zd-body-lg-line-height)",
            "fontWeight": "400"
          }
        ],
        "body": [
          "var(--zd-body-size)",
          {
            "lineHeight": "var(--zd-body-line-height)",
            "fontWeight": "400"
          }
        ],
        "label": [
          "var(--zd-label-size)",
          {
            "lineHeight": "var(--zd-label-line-height)",
            "fontWeight": "600"
          }
        ],
        "price": [
          "var(--zd-price-size)",
          {
            "lineHeight": "var(--zd-price-line-height)",
            "fontWeight": "700"
          }
        ],
        "caption": [
          "var(--zd-caption-size)",
          {
            "lineHeight": "var(--zd-caption-line-height)",
            "fontWeight": "400"
          }
        ],
        "micro": [
          "var(--zd-micro-size)",
          {
            "lineHeight": "var(--zd-micro-line-height)",
            "fontWeight": "600"
          }
        ],
        "h4": [
          "var(--zd-h4-size)",
          {
            "lineHeight": "var(--zd-h4-line-height)",
            "fontWeight": "600"
          }
        ],
        "body-sm": [
          "var(--zd-body-sm-size)",
          {
            "lineHeight": "var(--zd-body-sm-line-height)",
            "fontWeight": "400"
          }
        ],
        "label-sm": [
          "var(--zd-label-sm-size)",
          {
            "lineHeight": "var(--zd-label-sm-line-height)",
            "fontWeight": "600"
          }
        ],
        "table-header": [
          "var(--zd-table-header-size)",
          {
            "lineHeight": "var(--zd-table-header-line-height)",
            "fontWeight": "600"
          }
        ],
        "overline": [
          "var(--zd-overline-size)",
          {
            "lineHeight": "var(--zd-overline-line-height)",
            "fontWeight": "700"
          }
        ]
      },
      "fontFamily": {
        "sans": [
          "var(--zd-font-family)"
        ],
        "urdu": [
          "var(--zd-font-family-ur)"
        ]
      },
      "boxShadow": {
        "elevation-1": "var(--zd-shadow-elevation-1)",
        "elevation-2": "var(--zd-shadow-elevation-2)",
        "elevation-3": "var(--zd-shadow-elevation-3)",
        "focus-ring": "var(--zd-shadow-focus-ring)",
        "elevation-menu": "var(--zd-shadow-elevation-menu)"
      },
      "minHeight": {
        "touch": "var(--zd-size-touch-target)"
      },
      "minWidth": {
        "touch": "var(--zd-size-touch-target)"
      }
    }
  }
}

export default config
