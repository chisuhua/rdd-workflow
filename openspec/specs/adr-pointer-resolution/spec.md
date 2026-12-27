# adr-pointer-resolution Specification

## Purpose
TBD - created by archiving change make-adr-namespace-and-pointer-gate-configurable. Update Purpose after archive.

## Requirements

### Requirement: ADR 编号形态 SHALL 可配置

`.rddf/project.yaml` 的 `adr.namespaces`（前缀族列表 `{prefix, digits}`，缺省为单族 `ADR-` + 4 位）SHALL 驱动编号解析；文件发现（ID 提取）、引用解析与 canonical ID 规范化 SHALL 共用同一解析器 `_lib/adr_namespace.py`；缺省形态下解析结果与改动前一致

#### Scenario: 系列命名的引用被解析

- **WHEN** 项目配置把编号形态设为系列形态（如 `ADR-CEP-` 4 位），文档中含一个指向不存在 ADR 的系列引用，且指针闸运行
- **THEN** 闸报出该未解析引用且退出码非零

### Requirement: 解析器失明 SHALL 可检出

当扫描面（排除类之外）内存在形态无关探针（`ADR-[A-Za-z0-9-]+`）命中的 ADR 类文本，但当前编号形态解析不到任何引用时，闸 SHALL 报出「解析器可能失明」并失败；SHALL NOT 以「无悬空引用」结案；扫描面无 ADR 类文本时 SHALL NOT 报失明

#### Scenario: 假绿被拦

- **WHEN** 扫描面内存在至少一个 ADR 引用文本（如 `ADR-ZZZ-0001`），当前编号形态（`ADR-CEP-` 4 位）解析不到任何引用，且闸运行
- **THEN** 闸报出一条含失明字样的 finding 且退出码非零

### Requirement: 指针解析闸 SHALL 支持 grandfather 基线且只减不增

闸 SHALL 读入机读基线文件（键含文件与引用文本）；基线内的既有命中 SHALL 不报红，基线外的命中 SHALL 必红；基线缺失或为空且存在命中时 SHALL 失败（不得全部当存量放行）；基线 SHALL 只减不增且闸 SHALL NOT 改写基线文件

#### Scenario: 基线外的命中必红

- **WHEN** 基线文件登记了一处既有命中，而当前扫描多出一处未登记的命中（或同文件换了一个新的悬空引用文本）
- **THEN** 闸只对未登记的那一处报红

### Requirement: 既有 ADR-NNNN 仓 SHALL 行为逐字不变

未配置 `adr.namespaces` 时 SHALL 沿用 `ADR-<4 位数字>` 形态；既有相关测试 SHALL 全绿；旧格式 handoff 不新增跨树误报

#### Scenario: 缺省形态不变

- **WHEN** 项目未配置编号形态，且既有 ADR-NNNN 仓的测试运行
- **THEN** 全部通过，且解析出的引用集合与改动前一致
