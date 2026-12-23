create table cycles as
with steps as (
select case_id,
max(case when activity='Record Goods Receipt' then ts end) gr,
max(case when activity='Record Invoice Receipt' then ts end) ir,
max(case when activity='Clear Invoice' then ts end) cl
from events group by case_id
having sum(activity='Record Goods Receipt')=1
and sum(activity='Record Invoice Receipt')=1
and sum(activity='Clear Invoice')=1
and sum(activity in ('Cancel Goods Receipt','Cancel Invoice Receipt','Record Subsequent Invoice','Cancel Subsequent Invoice','Delete Purchase Order Item','Change Price','Change Quantity'))=0)
select case_id,category,gr,ir,cl from steps join items using(case_id)
where category like '3-way%';
create unique index cycle_case on cycles(case_id);
