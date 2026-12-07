cmake_minimum_required(VERSION 3.25)

project(preprocessing)

set(CMAKE_CXX_STANDARD 23)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

find_package(Arrow REQUIRED)
find_package(Parquet REQUIRED)
find_package(OpenMP REQUIRED)
find_package(OpenSSL REQUIRED)

set(SOURCES
        main.cpp
        cards.hpp
        aggregation.hpp
        aggregation.cpp
        parquet_aggregation.hpp
        parquet_aggregation.cpp
        serialization.hpp
        serialization.cpp
        verification.hpp
        verification.cpp
)

add_executable(${PROJECT_NAME} ${SOURCES})

target_link_libraries(${PROJECT_NAME} PRIVATE
        Arrow::arrow_shared
        Parquet::parquet_shared
        OpenMP::OpenMP_CXX
        OpenSSL::Crypto
)

target_compile_options(${PROJECT_NAME} PRIVATE
        -Wall
        -Wextra
        -Wpedantic
)
