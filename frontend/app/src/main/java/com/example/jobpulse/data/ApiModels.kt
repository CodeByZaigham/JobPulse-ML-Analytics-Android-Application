package com.example.jobpulse.data

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

// These mirror backend/openapi.json. Required keys never receive Kotlin defaults.
// A required, nullable key must be sent explicitly, so a missing key fails decoding.
// Calendar dates and market IDs remain strings (including occupation ID "0").
@Serializable
data class Status(val status: String)

@Serializable
data class ErrorDetail(val code: String, val message: String, val fields: List<String>)

@Serializable
data class ErrorResponse(val error: ErrorDetail)

@Serializable
data class Market(
    @SerialName("segment_type") val segmentType: String,
    @SerialName("segment_id") val segmentId: String,
    val name: String
)

@Serializable
data class Metadata(
    @SerialName("data_from") val dataFrom: String,
    @SerialName("data_through") val dataThrough: String,
    val source: String,
    @SerialName("forecast_date") val forecastDate: String,
    @SerialName("forecast_horizon_days") val forecastHorizonDays: Long,
    @SerialName("test_from") val testFrom: String,
    @SerialName("test_through") val testThrough: String,
    @SerialName("training_through") val trainingThrough: String,
    @SerialName("default_model") val defaultModel: String,
    @SerialName("snapshot_id") val snapshotId: String
)

@Serializable
data class Dashboard(
    val postings: Long,
    val vacancies: Long,
    @SerialName("data_from") val dataFrom: String,
    @SerialName("data_through") val dataThrough: String,
    @SerialName("raw_rows") val rawRows: Long,
    val days: Long,
    @SerialName("province_count") val provinceCount: Long,
    @SerialName("occupation_count") val occupationCount: Long,
    @SerialName("postings_without_province") val postingsWithoutProvince: Long
)

@Serializable
data class Ranking(
    val postings: Long,
    val vacancies: Long,
    val market: Market
)

@Serializable
data class Rankings(
    @SerialName("data_from") val dataFrom: String,
    @SerialName("data_through") val dataThrough: String,
    val items: List<Ranking>
)

@Serializable
data class Period(
    val postings: Long,
    val vacancies: Long,
    @SerialName("start_date") val startDate: String,
    @SerialName("end_date") val endDate: String
)

@Serializable
data class Trend(
    val market: Market,
    val interval: String,
    @SerialName("start_date") val startDate: String,
    @SerialName("end_date") val endDate: String,
    val points: List<Period>
)

@Serializable
data class Salary(
    @SerialName("segment_id") val segmentId: String?,
    val name: String,
    @SerialName("postings_with_salary") val postingsWithSalary: Long,
    val p25: Double,
    val median: Double,
    val p75: Double
)

@Serializable
data class Salaries(
    @SerialName("data_from") val dataFrom: String,
    @SerialName("data_through") val dataThrough: String,
    val dimension: String,
    val currency: String,
    val basis: String,
    val items: List<Salary>
)

@Serializable
data class Model(
    val id: String,
    val name: String,
    @SerialName("is_default") val isDefault: Boolean
)

@Serializable
data class Estimate(
    val model: String,
    @SerialName("predicted_vacancies") val predictedVacancies: Double
)

@Serializable
data class Forecast(
    val model: String,
    @SerialName("predicted_vacancies") val predictedVacancies: Double,
    val market: Market,
    @SerialName("data_through") val dataThrough: String,
    @SerialName("forecast_date") val forecastDate: String,
    @SerialName("forecast_horizon_days") val forecastHorizonDays: Long,
    @SerialName("actual_vacancies") val actualVacancies: Long?
)

@Serializable
data class Comparison(
    val market: Market,
    @SerialName("data_through") val dataThrough: String,
    @SerialName("forecast_date") val forecastDate: String,
    @SerialName("forecast_horizon_days") val forecastHorizonDays: Long,
    @SerialName("actual_vacancies") val actualVacancies: Long?,
    val estimates: List<Estimate>
)

@Serializable
data class Observation(
    @SerialName("forecast_date") val forecastDate: String,
    @SerialName("actual_vacancies") val actualVacancies: Long,
    @SerialName("predicted_vacancies") val predictedVacancies: Double
)

@Serializable
data class History(
    val market: Market,
    val model: String,
    @SerialName("start_date") val startDate: String,
    @SerialName("end_date") val endDate: String,
    val points: List<Observation>
)

@Serializable
data class Metrics(
    val model: String,
    val n: Long,
    val mae: Double,
    val rmse: Double,
    @SerialName("wape_pct") val wapePct: Double?,
    val r2: Double?,
    val bias: Double
)

@Serializable
data class ModelScore(
    @SerialName("segment_type") val segmentType: String?,
    @SerialName("segment_id") val segmentId: String?,
    @SerialName("test_from") val testFrom: String,
    @SerialName("test_through") val testThrough: String,
    val metrics: Metrics
)

@Serializable
data class ModelComparison(
    @SerialName("test_from") val testFrom: String,
    @SerialName("test_through") val testThrough: String,
    val metrics: List<Metrics>
)
