# 字段字典
原名按 build.py HEADERS 顺序逐列对应 schema.sql。除 seq 为整数外均保留文本，编号保留前导零。
- items 每行一条。case_id 为轨迹键，doc 和 item 为凭证与行号联合唯一键。company 公司，vendor 与 vendor_name 供应商编号和名称，doc_type 凭证类型，doc_category 凭证类别，item_type 项目类型，category 匹配类别，gr_required 收货标志，gr_based 基于收货验票标志，area、subarea、classification 分别为支出领域、子领域、分类，source 来源系统。
- events 每事件一条。case_id 外键，seq 为行内原序号，从 1 开始。activity 活动，ts 原 UTC 时间含毫秒及 Z，amount_raw 为 Cumulative net worth (EUR) 脱敏值，不跨活动求和。resource 资源，user_id 用户。NONE 是字面占位值，不计入空串。
- cycles 每入选行一条。case_id、category 同上，gr、ir、cl 为三节点原时间。
- quality.json 中 blank 按空串计，flags 为类别、两个标志和行数，bad_tracks 为缺事件或序号不连续的行数。time_quality 依次为最早、最晚、同一行相邻同刻对数和倒序对数。cycles 依次为类别、入选数、先收票数、提前清账数、交集数。
