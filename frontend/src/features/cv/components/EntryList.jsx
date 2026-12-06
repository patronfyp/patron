import { Button, Checkbox, Col, Form, Input, Row } from 'antd'

import plusIcon from '@/assets/icons/plus-12.svg'
import trashIcon from '@/assets/icons/trash.svg'
import Icon from '@/shared/components/Icon/Icon'

import { CV_LIMITS, ENTRY_SECTIONS } from '../lib/cvLimits'

import BulletList from './BulletList'
import styles from './EntryList.module.css'
import MonthInput from './MonthInput'

const EMPTY_ENTRY = {
  title: '',
  organisation: '',
  location: '',
  start: null,
  end: null,
  current: false,
  bullets: [],
}

/**
 * One kind of entry list - experience, education, projects or certifications -
 * up to 20 entries, each with dates and bullet points.
 *
 * @param {object} props
 * @param {'experience' | 'education' | 'projects' | 'certifications'} props.section
 * @param {({ domain: string } | null)[]} [props.marks] - verified marks, one per saved entry
 */
function EntryList({ section, marks = [] }) {
  const { item, titleLabel, orgLabel } = ENTRY_SECTIONS[section]

  return (
    <Form.List name={section}>
      {(fields, { add, remove }) => (
        <div className={styles.list}>
          {fields.length === 0 ? <p className={styles.empty}>{`No ${item}s yet.`}</p> : null}
          {fields.map((field, index) => {
            const mark = marks[index]
            return (
              <fieldset key={field.key} className={styles.entry}>
                <legend className={styles.legend}>
                  {`${item[0].toUpperCase()}${item.slice(1)} ${index + 1}`}
                  {mark ? <span className={styles.mark}>{`Verified · ${mark.domain}`}</span> : null}
                </legend>
                <Button
                  type="text"
                  className={styles.remove}
                  aria-label={`Remove ${item} ${index + 1}`}
                  icon={<Icon src={trashIcon} size={14} />}
                  onClick={() => remove(field.name)}
                />
                <Row gutter={12}>
                  <Col xs={24} sm={12}>
                    <Form.Item name={[field.name, 'title']} label={titleLabel}>
                      <Input maxLength={CV_LIMITS.title} />
                    </Form.Item>
                  </Col>
                  <Col xs={24} sm={12}>
                    <Form.Item name={[field.name, 'organisation']} label={orgLabel}>
                      <Input maxLength={CV_LIMITS.organisation} />
                    </Form.Item>
                  </Col>
                </Row>
                <Row gutter={12}>
                  <Col xs={24} sm={8}>
                    <Form.Item name={[field.name, 'location']} label="Location">
                      <Input maxLength={CV_LIMITS.location} />
                    </Form.Item>
                  </Col>
                  <Col xs={12} sm={8}>
                    <Form.Item name={[field.name, 'start']} label="From">
                      <MonthInput label="From" />
                    </Form.Item>
                  </Col>
                  <Col xs={12} sm={8}>
                    <Form.Item noStyle dependencies={[[section, field.name, 'current']]}>
                      {({ getFieldValue }) => (
                        <Form.Item name={[field.name, 'end']} label="To">
                          <MonthInput
                            label="To"
                            disabled={getFieldValue([section, field.name, 'current'])}
                          />
                        </Form.Item>
                      )}
                    </Form.Item>
                  </Col>
                </Row>
                <Form.Item name={[field.name, 'current']} valuePropName="checked">
                  <Checkbox>I’m still here</Checkbox>
                </Form.Item>
                <BulletList
                  name={[field.name, 'bullets']}
                  basePath={[section, field.name, 'bullets']}
                  label="Points"
                />
              </fieldset>
            )
          })}
          <Button
            className={styles.add}
            icon={<Icon src={plusIcon} size={12} />}
            disabled={fields.length >= CV_LIMITS.entries}
            onClick={() => add({ ...EMPTY_ENTRY })}
          >
            {`Add a ${item}`}
          </Button>
        </div>
      )}
    </Form.List>
  )
}

export default EntryList
