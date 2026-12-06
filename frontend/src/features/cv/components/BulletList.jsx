import { Button, Form, Input } from 'antd'

import plusIcon from '@/assets/icons/plus-12.svg'
import trashIcon from '@/assets/icons/trash.svg'
import Icon from '@/shared/components/Icon/Icon'

import { CV_LIMITS } from '../lib/cvLimits'

import styles from './BulletList.module.css'
import { useImprove } from './ImproveWithAi'

/** One bullet: its field, an "Improve with AI" icon, and Remove. */
function BulletRow({ field, index, label, path, onRemove }) {
  const text = Form.useWatch(path)
  const { button, suggestion } = useImprove({
    part: 'bullet',
    text,
    path,
    label: `${label.toLowerCase().replace(/s$/, '')} ${index + 1}`,
    compact: true,
  })

  return (
    <div className={styles.entry}>
      <div className={styles.row}>
        <Form.Item name={field.name} className={styles.item}>
          <Input.TextArea
            aria-label={`${label} ${index + 1}`}
            autoSize={{ minRows: 1, maxRows: 4 }}
            maxLength={CV_LIMITS.bullet}
            placeholder="What you did, and what came of it"
          />
        </Form.Item>
        {button}
        <Button
          type="text"
          aria-label={`Remove ${label.toLowerCase()} ${index + 1}`}
          icon={<Icon src={trashIcon} size={14} />}
          onClick={onRemove}
        />
      </div>
      {suggestion}
    </div>
  )
}

/**
 * Bullet points under an entry or a custom section, at most 12 of 300
 * characters each (ADR 0030). Plain text: no bold or links.
 *
 * @param {object} props
 * @param {(string|number)[]} props.name - the Form.List path, inside its parent list
 * @param {(string|number)[]} props.basePath - the same list from the top of the form
 * @param {string} props.label
 */
function BulletList({ name, basePath, label }) {
  return (
    <Form.List name={name}>
      {(fields, { add, remove }) => (
        <div className={styles.list}>
          <span className={styles.label}>
            {label} <span className={styles.count}>{`${fields.length}/${CV_LIMITS.bullets}`}</span>
          </span>
          {fields.map((field, index) => (
            <BulletRow
              key={field.key}
              field={field}
              index={index}
              label={label}
              path={[...basePath, field.name]}
              onRemove={() => remove(field.name)}
            />
          ))}
          <Button
            type="link"
            className={styles.add}
            icon={<Icon src={plusIcon} size={12} />}
            disabled={fields.length >= CV_LIMITS.bullets}
            onClick={() => add('')}
          >
            Add a point
          </Button>
        </div>
      )}
    </Form.List>
  )
}

export default BulletList
