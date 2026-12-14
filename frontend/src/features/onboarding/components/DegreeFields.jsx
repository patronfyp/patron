import { Col, Form, Input, Row, Select } from 'antd'

import chevronDownIcon from '@/assets/icons/chevron-down.svg'
import Icon from '@/shared/components/Icon/Icon'

// The backend accepts 1950 up to eight years ahead (profiles/schemas.py).
const FIRST_YEAR = 1950
const LAST_YEAR = new Date().getFullYear() + 8
const GRADUATION_YEARS = Array.from({ length: LAST_YEAR - FIRST_YEAR + 1 }, (_, index) => {
  const year = LAST_YEAR - index
  return { value: year, label: String(year) }
})

/** Degree and graduation year, side by side. */
function DegreeFields() {
  return (
    <Row gutter={16}>
      <Col xs={24} sm={12}>
        <Form.Item
          name="degree"
          label="Degree"
          rules={[{ required: true, message: 'Enter your degree' }]}
        >
          <Input placeholder="e.g. BSc Computer Science" maxLength={150} />
        </Form.Item>
      </Col>
      <Col xs={24} sm={12}>
        <Form.Item
          name="graduation_year"
          label="Graduation year"
          rules={[{ required: true, message: 'Select your graduation year' }]}
        >
          <Select
            showSearch
            placeholder="Year"
            options={GRADUATION_YEARS}
            suffixIcon={<Icon src={chevronDownIcon} />}
          />
        </Form.Item>
      </Col>
    </Row>
  )
}

export default DegreeFields
