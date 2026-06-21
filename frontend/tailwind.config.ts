import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: ["class"],
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./hooks/**/*.{ts,tsx}", "./lib/**/*.{ts,tsx}", "./services/**/*.{ts,tsx}", "./store/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        border: "var(--color-border)",
        input: "var(--color-border-focus)",
        ring: "var(--color-accent)",
        background: "var(--color-bg-base)",
        foreground: "var(--color-text-primary)",
        primary: {
          DEFAULT: "var(--color-accent)",
          foreground: "var(--color-bg-base)",
          hover: "var(--color-accent-hover)",
          muted: "var(--color-accent-muted)"
        },
        secondary: {
          DEFAULT: "var(--color-bg-surface)",
          foreground: "var(--color-text-primary)"
        },
        muted: {
          DEFAULT: "var(--color-bg-hover)",
          foreground: "var(--color-text-secondary)"
        },
        accent: {
          DEFAULT: "var(--color-accent)",
          foreground: "var(--color-text-primary)"
        },
        destructive: {
          DEFAULT: "var(--color-error)",
          foreground: "var(--color-text-primary)"
        },
        card: {
          DEFAULT: "var(--color-bg-surface)",
          foreground: "var(--color-text-primary)"
        }
      },
      borderRadius: {
        lg: "var(--radius-lg)",
        md: "var(--radius-md)",
        sm: "var(--radius-sm)"
      },
      boxShadow: {
        soft: "0 18px 60px -35px rgba(16, 24, 40, 0.45)"
      },
      keyframes: {
        "accordion-down": {
          from: { height: "0" },
          to: { height: "var(--radix-accordion-content-height)" }
        },
        "accordion-up": {
          from: { height: "var(--radix-accordion-content-height)" },
          to: { height: "0" }
        },
        "pulse-soft": {
          "0%, 100%": { opacity: "0.48" },
          "50%": { opacity: "1" }
        }
      },
      animation: {
        "pulse-soft": "pulse-soft 1.6s ease-in-out infinite"
      }
    }
  },
  plugins: []
};

export default config;
