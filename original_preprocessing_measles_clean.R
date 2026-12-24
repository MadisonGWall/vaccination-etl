# load packages
library(tidyverse)
library(janitor)
library(readxl)

# virginia was accidentally not included on their github individually so we will need to filter from their combined dataframe
measles <- read_csv("data/measles_schools.csv")

# now we will load each individual state and prep our data
arizona <- read_csv("data/states/arizona.csv")
california <- read_csv("data/states/california.csv", na = c("", "#N/A", "NA"))
colorado <- read_csv("data/states/colorado.csv")
conneticut <- read_csv("data/states/conneticut.csv")
florida <- read_csv("data/states/florida.csv")
idaho <- read_csv("data/states/idaho.csv")
idaho <- idaho |>
  mutate(
    enroll = enrollment
  ) |>
  select(-enrollment)
illinois <- read_csv("data/states/illinois.csv", col_select = -matcher)
maine <- read_csv("data/states/maine.csv")
massachusetts <- read_csv("data/states/massachusetts.csv")
michigan <- read_csv("data/states/michigan.csv")
minnesota <- read_csv("data/states/minnesota.csv", na = c("", "#N/A", "NA"))
minnesota <- minnesota |>
  mutate(lat = as.numeric(lat))
montana <- read_csv("data/states/montana.csv", na = c("", "#REF!", "NA"))
missouri <- read_csv("data/states/missouri.csv")
newJersey <- read_csv("data/states/newJersey.csv")
newYork <- read_csv("data/states/newYork.csv")
newYork <- newYork |>
  mutate(
    overall = overal
  ) |>
  select(-overal)
northCarolina <- read_csv("data/states/northCarolina.csv", na = c("", "#N/A", "NA"))
northDakota <- read_csv("data/states/northDakota.csv")
ohio <- read_csv("data/states/ohio.csv")
oklahoma <- read_csv("data/states/oklahoma.csv")
utah <- read_csv("data/states/utah.csv")
tennessee <- read_csv("data/states/tennessee.csv")
wisconsin <- read_csv("data/states/wisconsin.csv")
vermont <- read_csv("data/states/vermont.csv")
virginia <- read_csv("data/measles_schools.csv")
virginia <- virginia |>
  filter(state == "Virginia")
rhodeIsland <- read_csv("data/states/rhodeIsland.csv")
oregon <- read_csv("data/states/oregon.csv")
washington <- read_csv("data/states/washington.csv")
washington <- washington |>
  mutate(
    enroll = enrollment
  ) |>
  select(-enrollment)
arkansas <- read_csv("data/states/arkansas.csv")
iowa <- read_csv("data/states/iowa.csv")
pennsylvania <- read_csv("data/states/pennsylvania.csv")
pennsylvania <- pennsylvania |>
  mutate(
    year = as.character(year)
  )
southDakota <- read_csv("data/states/southDakota.csv")
texas <- read_csv("data/states/texas.csv")

# bind rows to create one big data frame with all states
measles_clean <- bind_rows(california, colorado, conneticut, florida, illinois,
                           maine, michigan, missouri, newJersey, newYork, northCarolina,
                           northDakota, oklahoma, utah, washington, tennessee, idaho,
                           wisconsin, virginia, vermont, rhodeIsland, oregon, arizona,
                           arkansas, iowa, massachusetts, minnesota, montana, ohio,
                           pennsylvania, southDakota, texas)

# remove district and address column. Also remove duplicates since each school has multiple entries.
measles_clean <- measles_clean |>
  mutate(
    county = ifelse(is.na(county), district, county)
  ) |>
  select(-district, -address) |>
  group_by(index, state, name, city, county) |>
  slice_head(n = 1) |>
  ungroup() |>
  arrange(state)

# add regions
northeast <- c("Connecticut", "Maine", "Massachusetts","New Jersey",
               "New York", "Pennsylvania", "Rhode Island", "Vermont")
south <- c("Arkansas", "Florida", "Missouri", "North Carolina",
           "Oklahoma", "Tennessee", "Texas", "Virginia")
midwest <- c("Illinois", "Iowa", "Michigan", "Minnesota",
             "North Dakota", "Ohio", "South Dakota", "Wisconsin")
west <- c("Arizona", "California", "Colorado", "Idaho",
          "Montana", "Oregon", "Utah", "Washington")

# assign regions, clean school names, replace missing mmr values
measles_clean <- measles_clean |>
  mutate(
    region = case_when(
      state %in% northeast ~ "Northeast",
      state %in% south ~ "South",
      state %in% midwest ~ "Midwest",
      state %in% west ~ "West"),
    name = str_to_title(name),
    name = str_squish(name),
    name = str_replace(name, "\\s+(School|Schoo|Sch.|Sch)$", ""),
    name = str_replace(name, "(?<!&)\\sSc$", ""),
    name = str_replace(name, "\\s+(Elem|Elem.)$", ""),
    city = str_replace(city, ",\\s*[A-Za-z]{2}$", ""),
    name = str_replace_all(name, '"', ''),
    mmr = if_else(mmr == -1, NA, mmr)
  )

# only keep schools with enrollment greater than or equal to 20
measles_clean <- measles_clean |>
  filter(enroll >= 20)

# create total exemption column
measles_clean$total_exemption <- rowSums(measles_clean[, c("xmed", "xper", "xrel")], na.rm = TRUE)
measles_clean <- measles_clean |>
  mutate(
    total_exemption = if_else(is.na(xmed) & is.na(xper) & is.na(xrel), NA, total_exemption)
  )

write_csv(measles_clean, "data/measles_clean.csv")