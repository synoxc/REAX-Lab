(module
  (func (export "scale") (param i32) (result i32)
    local.get 0
    i32.const 5
    i32.mul
    i32.const -7
    i32.add)
  (func (export "wide") (param i64 i64) (result i64)
    local.get 0
    local.get 1
    i64.shr_u
    i64.const -1
    i64.xor)
  (func (export "fallback") (param i32 i32) (result i32)
    local.get 1
    local.get 0
    local.get 0
    i32.eqz
    select))
