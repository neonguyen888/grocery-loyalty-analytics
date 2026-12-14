select * from {{ ref('mart_client_rfm') }}
where least(r_score, f_score, m_score) < 1 or greatest(r_score, f_score, m_score) > 5
