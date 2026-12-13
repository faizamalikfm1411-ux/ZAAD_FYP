/**
 * Path to a file in /public, prefixed with the app's base path so it also works
 * when the app is served from a sub-folder (e.g. GitHub Pages at /ZAAD_FYP/).
 */
export const asset = (path: string) => `${import.meta.env.BASE_URL}${path.replace(/^\//, '')}`
