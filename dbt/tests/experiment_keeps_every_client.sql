-- The join to dim_client must not drop anyone from the experiment.
select count(*) as missing
from {{ ref('stg_uplift_train') }} e
left join {{ ref('mart_experiment') }} m using (client_id)
where m.client_id is null
having count(*) > 0
