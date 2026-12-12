type Props = { dishId: string }

// Decorative illustrations, not photographs of the restaurant's dishes.
export default function DishArtwork({ dishId }: Props) {
  return (
    <svg viewBox="0 0 240 160" fill="none" aria-hidden="true" className="dish-artwork">
      <ellipse cx="120" cy="137" rx="79" ry="10" fill="#30281e" opacity=".09" />
      {dishId.includes('burger') ? <>
        <path d="M54 75c2-29 25-47 66-47s64 18 66 47H54Z" fill="#efae43" stroke="#513c27" strokeWidth="3" />
        <path d="m77 49 6-3m25-8 5 4m25-2 6-1m19 14 4 3m-55 1 5-2m-21 10 4 1" stroke="#fff3d1" strokeWidth="4" strokeLinecap="round" />
        <path d="m51 82 17-5 17 7 18-5 17 7 20-7 18 4 15-6 18 5-5 12H57Z" fill="#6c8444" />
        <rect x="53" y="92" width="135" height="13" rx="6" fill="#b8442d" />
        <path d="m62 101 36 21 31-20" fill="#ffc43b" />
        <rect x="53" y="107" width="135" height="15" rx="7" fill="#634331" />
        <path d="M55 124h132c-1 15-12 18-29 18H84c-17 0-28-3-29-18Z" fill="#e5a13e" stroke="#513c27" strokeWidth="3" />
      </> : dishId.includes('pizza') ? <>
        <path d="M62 40q63-31 127 10l-74 91Z" fill="#eab066" stroke="#704923" strokeWidth="3" strokeLinejoin="round" />
        <path d="M70 49q55-25 106 7l-59 72Z" fill="#ffd674" />
        <path d="M62 40q63-31 127 10" stroke="#c8843b" strokeWidth="15" strokeLinecap="round" />
        <circle cx="100" cy="62" r="12" fill="#bb4233" /><circle cx="146" cy="64" r="12" fill="#bb4233" /><circle cx="116" cy="101" r="12" fill="#bb4233" />
        <path d="m119 60 6 6m16 20 5-5m-42 8 2 5" stroke="#66834a" strokeWidth="5" strokeLinecap="round" />
      </> : <>
        <ellipse cx="120" cy="81" rx="65" ry="20" fill="#f4dfb2" />
        <path d="M56 82h128c-7 36-25 52-64 52S63 118 56 82Z" fill={dishId.includes('kheer') || dishId.includes('dessert') ? '#e8b0a0' : '#d7a84e'} stroke="#70553e" strokeWidth="3" />
        <path d="m79 72 16-8 13 11 18-9 17 8 15-7" stroke="#fff7e4" strokeWidth="9" strokeLinecap="round" />
        <path d="m92 73 8-3m35 3 7-3m-24-8 3-4" stroke="#7c8e4c" strokeWidth="5" strokeLinecap="round" />
        <path d="M103 45c-10-9 9-12 0-22m21 22c-10-9 9-12 0-22m21 22c-10-9 9-12 0-22" stroke="#a48d70" strokeWidth="2" strokeLinecap="round" />
      </>}
    </svg>
  )
}
