-- SPDX-FileCopyrightText: 2026 NOI Techpark <digital@noi.bz.it>
--
-- SPDX-License-Identifier: CC0-1.0

-- this script deletes the data types written by the first version of the pollution v2 road weather elaboration (one
-- type per forecast step, ROADCAST-RW_FORECAST_<minutes>, plus ROADCAST-RW_FORECAST_CONF_LEVEL) together with all their
-- measurements. They are replaced by the single json type ROADCAST-RW_FORECAST, which is not touched.

set search_path=intimev2,public;

create temporary table tmp_delete_type as
select t.id as type_id, t.cname
from type t
where t.cname like '%ROADCAST-RW\_FORECAST\_%';

create temporary table tmp_delete as
select ts.id as timeseries_id, ts.value_table
from timeseries ts
join tmp_delete_type d on d.type_id = ts.type_id;

-- DOUBLE

delete from measurementhistory mh
using tmp_delete b
where b.value_table = 'measurement'
and mh.timeseries_id = b.timeseries_id;

delete from measurement m
using tmp_delete b
where b.value_table = 'measurement'
and m.timeseries_id = b.timeseries_id;

-- JSON

delete from measurementjsonhistory mh
using tmp_delete b
where b.value_table = 'measurementjson'
and mh.timeseries_id = b.timeseries_id;

delete from measurementjson m
using tmp_delete b
where b.value_table = 'measurementjson'
and m.timeseries_id = b.timeseries_id;

-- STRING

delete from measurementstringhistory mh
using tmp_delete b
where b.value_table = 'measurementstring'
and mh.timeseries_id = b.timeseries_id;

delete from measurementstring m
using tmp_delete b
where b.value_table = 'measurementstring'
and m.timeseries_id = b.timeseries_id;

-- TIMESERIES AND TYPES

delete from timeseries_stats ts
using tmp_delete b
where ts.timeseries_id = b.timeseries_id;

delete from timeseries ts
using tmp_delete b
where ts.id = b.timeseries_id;

-- type and type_metadata reference each other
update type t
set meta_data_id = null
from tmp_delete_type d
where t.id = d.type_id;

delete from type_metadata tm
using tmp_delete_type d
where tm.type_id = d.type_id;

delete from type t
using tmp_delete_type d
where t.id = d.type_id;
