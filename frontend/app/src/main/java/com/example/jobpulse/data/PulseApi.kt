package com.example.jobpulse.data

import retrofit2.http.GET
import retrofit2.http.Path
import retrofit2.http.Query

/** The health checks live at the host root. The data routes are versioned separately. */
interface PulseApi {
    @GET("health")
    suspend fun health(): Status

    @GET("ready")
    suspend fun ready(): Status

    @GET("api/v1/metadata")
    suspend fun metadata(): Metadata

    @GET("api/v1/provinces")
    suspend fun provinces(): List<Market>

    @GET("api/v1/occupations")
    suspend fun occupations(): List<Market>

    @GET("api/v1/dashboard")
    suspend fun dashboard(): Dashboard

    @GET("api/v1/dashboard/top-provinces")
    suspend fun topProvinces(@Query("limit") limit: Int = 13): Rankings

    @GET("api/v1/dashboard/top-occupations")
    suspend fun topOccupations(@Query("limit") limit: Int = 13): Rankings

    @GET("api/v1/demand/{segment_type}/{segment_id}")
    suspend fun demand(
        @Path("segment_type") kind: String,
        @Path("segment_id") id: String,
        @Query("interval") interval: String,
        @Query("start_date") start: String? = null,
        @Query("end_date") end: String? = null
    ): Trend

    @GET("api/v1/salaries/{dimension}")
    suspend fun salaries(@Path("dimension") dimension: String): Salaries

    @GET("api/v1/forecasts/compare")
    suspend fun compareForecasts(
        @Query("segment_type") kind: String,
        @Query("segment_id") id: String
    ): Comparison

    @GET("api/v1/forecasts/history")
    suspend fun history(
        @Query("segment_type") kind: String,
        @Query("segment_id") id: String,
        @Query("model") model: String,
        @Query("start_date") start: String? = null,
        @Query("end_date") end: String? = null
    ): History

    @GET("api/v1/forecasts/{segment_type}/{segment_id}")
    suspend fun forecast(
        @Path("segment_type") kind: String,
        @Path("segment_id") id: String,
        @Query("model") model: String
    ): Forecast

    @GET("api/v1/models")
    suspend fun models(): List<Model>

    @GET("api/v1/models/metrics")
    suspend fun metrics(
        @Query("model") model: String,
        @Query("segment_type") kind: String? = null,
        @Query("segment_id") id: String? = null
    ): ModelScore

    @GET("api/v1/models/comparison")
    suspend fun compareModels(): ModelComparison
}
