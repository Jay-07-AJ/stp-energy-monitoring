import { createContext, useContext, useEffect, useState } from "react";

type ThemeValue = { theme: "light" | "dark"; toggle: () => void; motion: boolean; setMotion: (value: boolean) => void };

const ThemeContext = createContext<ThemeValue | null>(null);

export function ThemeProvider({ children }: { children: React.ReactNode }) {
  const [theme, setTheme] = useState<"light" | "dark">(() => (localStorage.getItem("stp-theme") === "dark" ? "dark" : "light"));
  const [motion, setMotionState] = useState(() => localStorage.getItem("stp-motion") !== "off");

  useEffect(() => {
    document.documentElement.classList.toggle("dark", theme === "dark");
    localStorage.setItem("stp-theme", theme);
  }, [theme]);

  useEffect(() => {
    document.documentElement.classList.toggle("reduce-motion", !motion);
    localStorage.setItem("stp-motion", motion ? "on" : "off");
  }, [motion]);

  return (
    <ThemeContext.Provider value={{ theme, toggle: () => setTheme((item) => (item === "dark" ? "light" : "dark")), motion, setMotion: setMotionState }}>
      {children}
    </ThemeContext.Provider>
  );
}

export function useTheme() {
  const value = useContext(ThemeContext);
  if (!value) throw new Error("ThemeProvider missing");
  return value;
}
