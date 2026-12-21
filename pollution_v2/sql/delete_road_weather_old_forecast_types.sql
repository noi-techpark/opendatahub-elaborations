-- SPDX-FileCopyrightText: 2026 NOI Techpark <digital@noi.bz.it>
--
-- SPDX-License-Identifier: CC0-1.0

-- this script deletes the data types written by earlier versions of the pollution v2 road weather elaboration
--   * ROADCAST-RW_FORECAST, the single json type of the first single-record version (now road-weather-forecast)
--   * ROADCAST-RW_FORECAST_<minutes> and ROADCAST-RW_FORECAST_CONF_LEVEL, one type per forecast step
-- together with all their measurements. The new type road-weather-forecast is not touched.
--
-- Only the timeseries of the stations with the stationtype and origin below are deleted. A type is deleted only if
-- no timeseries of other stations remain on it.
--
-- usage (nothing is changed unless the last argument is "commit"):
--   psql -v expected_timeseries=4 -v finish=rollback -f delete_road_weather_old_forecast_types.sql
--   psql -v expected_timeseries=4 -v finish=commit   -f delete_road_weather_old_forecast_types.sql
-- expected_timeseries is the number of timeseries you counted in a dry run; the script aborts if it does not match.

\set ON_ERROR_STOP on

begin;

set search_path=intimev2,public;

create temporary table tmp_delete_type on commit drop as
select t.id as type_id, t.cname
from type t
where t.cname ~ '^(.*_)?ROADCAST-RW_FORECAST(_([0-9]+|CONF_LEVEL))?$';

create temporary table tmp_delete on commit drop as
select ts.id as timeseries_id, ts.value_table
from timeseries ts
join tmp_delete_type d on d.type_id = ts.type_id
join station s on s.id = ts.station_id
where s.stationtype = 'RWISstation'
and s.origin = 'A22';

-- sanity checks: what is going to be deleted
select d.cname, ts.value_table, count(*) as timeseries
from tmp_delete b
join timeseries ts on ts.id = b.timeseries_id
join tmp_delete_type d on d.type_id = ts.type_id
group by 1, 2 order by 1, 2;

select 'timeseries to delete' as what, count(*) as n from tmp_delete;

create temporary table tmp_expected on commit drop as
select :expected_timeseries::bigint as n;

do $$
declare
  found bigint;
  expected bigint;
begin
  select count(*) into found from tmp_delete;
  select n into expected from tmp_expected;
  if found <> expected then
    raise exception 'expected % timeseries to delete, found %', expected, found;
  end if;
end $$;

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

-- TIMESERIES

delete from timeseries_stats ts
using tmp_delete b
where ts.timeseries_id = b.timeseries_id;

delete from timeseries ts
using tmp_delete b
where ts.id = b.timeseries_id;

-- TYPES: only the ones that are not used by any other timeseries anymore.
-- type and type_metadata reference each other
create temporary table tmp_delete_unused_type on commit drop as
select d.type_id
from tmp_delete_type d
where not exists (select 1 from timeseries ts where ts.type_id = d.type_id);

update type t
set meta_data_id = null
from tmp_delete_unused_type d
where t.id = d.type_id;

delete from type_metadata tm
using tmp_delete_unused_type d
where tm.type_id = d.type_id;

delete from type t
using tmp_delete_unused_type d
where t.id = d.type_id;

select 'types deleted' as what, count(*) as n from tmp_delete_unused_type;

:finish;
