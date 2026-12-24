"""Cities, and the fuel stations in them."""

from django.db import models


class City(models.Model):
    # What lookups match on, see repositories/cities.py.
    search_name = models.CharField(max_length=100)
    name = models.CharField(max_length=100)
    state = models.CharField(max_length=2)
    latitude = models.FloatField()
    longitude = models.FloatField()

    class Meta:
        verbose_name_plural = "cities"
        constraints = [
            models.UniqueConstraint(fields=["search_name", "state"], name="one_row_per_city"),
        ]

    def __str__(self):
        return f"{self.name}, {self.state}"


class Station(models.Model):
    opis_id = models.PositiveIntegerField(unique=True)
    name = models.CharField(max_length=200)
    address = models.CharField(max_length=200)
    city = models.ForeignKey(City, on_delete=models.CASCADE, related_name="stations")
    price = models.DecimalField(max_digits=5, decimal_places=3)

    def __str__(self):
        return f"{self.name} ({self.city})"
