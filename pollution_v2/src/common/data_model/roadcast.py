# SPDX-FileCopyrightText: NOI Techpark <digital@noi.bz.it>
#
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import absolute_import, annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional, List, Dict

from common.data_model import Station
from common.data_model.common import MeasureCollection, Measure, Provenance, DataType
from common.data_model.entry import GenericEntry
from common.settings import DATATYPE_PREFIX, PERIOD_1SEC


# name of the single json data type holding the whole road condition forecast of a model run
ROAD_WEATHER_FORECAST_TYPE = "road-weather-forecast"


@dataclass
class RoadCastStep:
    """
    A single forecast step: the road condition expected at `valid_time`, `lead_minutes` after the first roadcast time.
    """
    valid_time: datetime
    lead_minutes: int
    condition: str
    metro_code: int


@dataclass
class RoadCastEntry(GenericEntry):

    def __init__(self, station: Station, valid_time: datetime, entry_value: Optional[dict], period: Optional[int]):
        super().__init__(station, valid_time, period)
        self.entry_value = entry_value

    def __str__(self):
        return (
            f"station: {self.station.code}, valid_time: {self.valid_time}, entry_value: {self.entry_value}, "
            f"period: {self.period}")


@dataclass
class RoadCastForecast:
    """
    The outcome of a single run of the forecasting model for a station: all the forecast steps and the confidence.
    """
    station: Station
    forecast_start: datetime
    conf_level: int
    steps: List[RoadCastStep]

    def to_entry(self) -> RoadCastEntry:
        """
        The single entry stored in ODH for the run, timestamped with the forecast start.
        """
        return RoadCastEntry(
            station=self.station,
            valid_time=self.forecast_start,
            entry_value={
                "confidence": self.conf_level,
                "forecasts": [{
                    "time": step.valid_time.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "lead_minutes": step.lead_minutes,
                    "condition": step.condition,
                    "metro_code": step.metro_code,
                } for step in self.steps],
            },
            period=PERIOD_1SEC
        )


class RoadCastMeasure(Measure):
    """
    Measure representing roadcast.
    """

    @staticmethod
    def get_data_types() -> List[DataType]:
        """
        Returns the data types specific for this measure.

        :return: the data types specific for this measure
        """
        return [DataType(f"{DATATYPE_PREFIX}{ROAD_WEATHER_FORECAST_TYPE}",
                         "Road condition forecast steps and confidence level of a model run", "Roadcast", "-", {})]


@dataclass
class RoadCastMeasureCollection(MeasureCollection[RoadCastMeasure, Station]):

    @staticmethod
    def build_from_entries(roadcast_entries: List[RoadCastEntry],
                           provenance: Provenance, filter_is_valid=False) -> RoadCastMeasureCollection:
        """
        Build a RoadCastMeasureCollection from the list of roadcast entries.

        :param roadcast_entries: the roadcast entries from which generate the RoadCastMeasureCollection
        :param provenance: the provenance of the validation measures
        :param filter_is_valid: if True, processes only the measure with is_valid set to True TODO tenere?
        :return: a RoadCastMeasureCollection object containing the roadcast measures generated from the roadcast entries
        """
        data_types_dict: Dict[str, DataType] = {data_type.name: data_type for data_type in
                                                RoadCastMeasure.get_data_types()}

        roadcast_measures: List[RoadCastMeasure] = []
        for roadcast_entry in roadcast_entries:
            if not filter_is_valid or (filter_is_valid and roadcast_entry.entry_value == 1):
                roadcast_measures.append(RoadCastMeasure(
                    station=roadcast_entry.station,
                    data_type=data_types_dict[f"{DATATYPE_PREFIX}{ROAD_WEATHER_FORECAST_TYPE}"],
                    provenance=provenance,
                    period=roadcast_entry.period,
                    transaction_time=None,
                    valid_time=roadcast_entry.valid_time,
                    value=roadcast_entry.entry_value
                ))

        return RoadCastMeasureCollection(roadcast_measures)
