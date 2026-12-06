import { useEffect, useState } from 'react'

import { Select } from 'antd'

import { MIN_SEARCH_LENGTH, useSkillSuggestions } from '../hooks/useSkillSuggestions'

const SEARCH_DELAY_MS = 300

/**
 * Skills as tags, with suggestions from what people already write (#174,
 * ADR 0031). Anything can still be typed: the suggestions only help spelling
 * stay the same. If the suggestions can't be loaded the box works as a plain
 * tag input. Used inside a Form.Item, which passes `value` and `onChange`.
 *
 * @param {import('antd').SelectProps} props
 */
function SkillsSelect({ value = [], onChange, ...rest }) {
  const [text, setText] = useState('')
  const [query, setQuery] = useState('')
  const [open, setOpen] = useState(false)

  useEffect(() => {
    const timer = setTimeout(() => setQuery(text), SEARCH_DELAY_MS)
    return () => clearTimeout(timer)
  }, [text])

  const { data } = useSkillSuggestions(query)
  const chosen = new Set(value.map((skill) => skill.toLowerCase()))
  // Only while something long enough is typed: a stale answer for an old
  // search must not show under an empty box.
  const showing = text.trim().length >= MIN_SEARCH_LENGTH
  const options = showing
    ? (data ?? [])
        .filter((skill) => !chosen.has(skill.toLowerCase()))
        .map((skill) => ({ value: skill, label: skill }))
    : []

  return (
    <Select
      mode="tags"
      value={value}
      onChange={onChange}
      options={options}
      onSearch={setText}
      filterOption={false}
      tokenSeparators={[',']}
      // No suggestions, no dropdown: the box is a plain tag input, where Enter
      // adds what was typed. With suggestions, Enter still adds what was
      // typed (it comes first in the list); the arrow keys or a click pick a
      // suggestion.
      open={open && options.length > 0}
      onOpenChange={setOpen}
      // The search text belongs to one pick: start fresh after each.
      onSelect={() => setText('')}
      onBlur={() => setText('')}
      {...rest}
    />
  )
}

export default SkillsSelect
