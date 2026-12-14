// Used only by tsconfig.offline.json when @types/react is not installed (real builds use @types/react).
declare module "react" {
  export type ReactNode = any; export type CSSProperties = any; export type FormEvent = any; export type ChangeEvent<T = any> = any; export type KeyboardEvent<T = any> = any; export type MouseEvent<T = any> = any;
  export function useState<T>(i: T | (() => T)): [T, (v: T | ((p: T) => T)) => void];
  export function useEffect(f: () => void | (() => void), deps?: any[]): void; export function useLayoutEffect(f: () => void | (() => void), deps?: any[]): void;
  export function useRef<T>(i?: T | null): { current: T | null } & { current: any };
  export function useMemo<T>(f: () => T, deps: any[]): T; export function useCallback<T extends (...a: any[]) => any>(f: T, deps: any[]): T;
  export function createContext<T>(d: T): { Provider: any; _t?: T }; export function useContext<T>(c: { Provider: any; _t?: T }): T;
  export function useSyncExternalStore<T>(sub: (cb: () => void) => () => void, snap: () => T, server?: () => T): T;
  export const Fragment: any, StrictMode: any;
}
declare module "react-dom/client" { export function createRoot(el: any): { render(n: any): void }; }
declare module "react/jsx-runtime" { export const jsx: any, jsxs: any, Fragment: any; }
declare namespace React { type ReactNode = any }
declare namespace JSX { interface IntrinsicElements { [k: string]: any } interface IntrinsicAttributes { [k: string]: any } interface Element { [k: string]: any } }
