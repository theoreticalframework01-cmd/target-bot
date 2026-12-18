import {
  createContext,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from 'react'

export type AppTheme = 'pearl' | 'obsidian' | 'gold'

const THEME_STORAGE_KEY = 'targethr-theme'

type ThemeContextValue = {
  theme: AppTheme
  setTheme: (next: AppTheme) => void
}

const ThemeContext = createContext<ThemeContextValue>({
  theme: 'pearl',
  setTheme: () => {},
})

export function ThemeProvider({ children }: { children: ReactNode }) {
  const [theme, setThemeState] = useState<AppTheme>(() => {
    try {
      const saved = window.localStorage.getItem(THEME_STORAGE_KEY)
      if (saved === 'pearl' || saved === 'obsidian' || saved === 'gold') {
        return saved
      }
    } catch {
      // ignore storage errors
    }
    return 'pearl'
  })

  useEffect(() => {
    document.documentElement.dataset.theme = theme
    try {
      window.localStorage.setItem(THEME_STORAGE_KEY, theme)
    } catch {
      // ignore storage errors
    }
  }, [theme])

  const setTheme = (next: AppTheme) => {
    setThemeState(next)
  }

  return (
    <ThemeContext.Provider value={{ theme, setTheme }}>
      {children}
    </ThemeContext.Provider>
  )
}

export function useTheme() {
  return useContext(ThemeContext)
}
