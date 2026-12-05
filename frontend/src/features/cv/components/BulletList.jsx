import { Button, Form, Input } from 'antd'

import plusIcon from '@/assets/icons/plus-12.svg'
import trashIcon from '@/assets/icons/trash.svg'
import Icon from '@/shared/components/Icon/Icon'

import { CV_LIMITS } from '../lib/cvLimits'

import styles from './BulletList.module.css'

/**
 * Bullet points under an entry or a custom section, at most 12 of 300
 * characters each (ADR 0030). Plain text: no bold or links.
 *
 * @param {{ name: (string|number)[], label: string }} props - `name` is the Form.List path
 */
function BulletList({ name, label }) {
  return (
    <Form.List name={name}>
      {(fields, { add, remove }) => (
        <div className={styles.list}>
          <span className={styles.label}>
            {label} <span className={styles.count}>{`${fields.length}/${CV_LIMITS.bullets}`}</span>
          </span>
          {fields.map((field, index) => (
            <div key={field.key} className={styles.row}>
              <Form.Item name={field.name} className={styles.item}>
                <Input.TextArea
                  aria-label={`${label} ${index + 1}`}
                  autoSize={{ minRows: 1, maxRows: 4 }}
                  maxLength={CV_LIMITS.bullet}
                  placeholder="What you did, and what came of it"
                />
              </Form.Item>
              <Button
                type="text"
                aria-label={`Remove ${label.toLowerCase()} ${index + 1}`}
                icon={<Icon src={trashIcon} size={14} />}
                onClick={() => remove(field.name)}
              />
            </div>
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
