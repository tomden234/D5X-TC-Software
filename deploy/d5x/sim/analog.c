// DTC virtual board (simulation only): replaces src/linux/analog.c
//
// SPDX-License-Identifier: GPL-3.0-or-later
//
// Returns the ADC value of a "Generic 3950" thermistor with 4.7k pull-up
// for the temperature of the thermal model in gpio.c.

#include <math.h> // exp
#include "command.h" // DECL_CONSTANT
#include "gpio.h" // gpio_adc_setup
#include "internal.h" // report_errno
#include "sched.h" // sched_shutdown

DECL_CONSTANT("ADC_MAX", 4095);

#define ANALOG_START (1<<12)

DECL_ENUMERATION_RANGE("pin", "analog0", ANALOG_START, 8);

double d5x_sim_temperature(int channel);
int d5x_sim_sensor_open(int channel);

struct gpio_adc
gpio_adc_setup(uint32_t pin)
{
    return (struct gpio_adc){ .fd = pin - ANALOG_START };
}

uint32_t
gpio_adc_sample(struct gpio_adc g)
{
    return 0;
}

uint16_t
gpio_adc_read(struct gpio_adc g)
{
    double t = d5x_sim_temperature(g.fd) + 273.15;
    if (d5x_sim_sensor_open(g.fd))
        return 4095; // plug pulled: the pull-up wins
    double r = 100000. * exp(3950. * (1. / t - 1. / 298.15));
    return (uint16_t)(4095. * r / (r + 4700.));
}

void
gpio_adc_cancel_sample(struct gpio_adc g)
{
}
