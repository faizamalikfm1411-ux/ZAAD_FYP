import { useMemo } from 'react'
import type { Category, Dish } from '../lib/api'
import { useApp, useUser } from './AppState'

/**
 * Taste memory (FR-MEM-04..06): one source for the greeting, Profile and ARIA.
 * It joins the dishes the account liked before (profile.tasteHistory, from the server)
 * with this device's favourites and confirmed intake, newest first.
 */
export function useTasteMemory() {
  const user = useUser()
  const { menu, favourites, intake } = useApp()

  return useMemo(() => {
    const ids = [
      ...intake.entries.map((e) => e.dishId).reverse(),
      ...[...favourites].reverse(),
      ...(user.tasteHistory ?? []),
    ]
    const dishes: Dish[] = []
    for (const id of ids) {
      const dish = menu.find((d) => d.id === id)
      if (dish && !dishes.includes(dish)) dishes.push(dish)
    }
    const counts = dishes.reduce<Record<string, number>>((acc, d) => ({ ...acc, [d.category]: (acc[d.category] ?? 0) + 1 }), {})
    const categories = Object.entries(counts).sort((a, b) => b[1] - a[1]).map(([c]) => c as Category)
    return { dishes, categories, isEmpty: dishes.length === 0 }
  }, [menu, favourites, intake.entries, user.tasteHistory])
}
