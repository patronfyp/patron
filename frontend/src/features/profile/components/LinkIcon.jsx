import { GithubOutlined, LinkedinFilled, LinkOutlined } from '@ant-design/icons'

const ICONS = { linkedin: LinkedinFilled, github: GithubOutlined, portfolio: LinkOutlined }

/** The mark for one of the profile's links; decorative, the link names itself. */
function LinkIcon({ kind, className }) {
  const Mark = ICONS[kind]
  return (
    <span className={className} aria-hidden="true">
      <Mark />
    </span>
  )
}

export default LinkIcon
